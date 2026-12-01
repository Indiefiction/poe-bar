"""Tray icon over D-Bus (StatusNotifierItem + DBusMenu), with Gio only.

GTK 4 has no tray API and libappindicator is GTK 3, so the two D-Bus
interfaces are served here directly. Works wherever a StatusNotifierWatcher
runs: KDE Plasma, Xfce, Cinnamon, Waybar, Ubuntu's GNOME; plain GNOME needs
the "AppIndicator support" extension.

Menu entries are dicts:
    {"label": "Height", "children": [...]}                      submenu
    {"label": "160 px", "radio": True, "state": True, "on": f} radio item
    {"label": "Autostart", "check": True, "state": False, "on": f}
    {"label": "Quit", "on": f}                                 plain item
    {"separator": True}
"on" is called with the entry dict when the entry is clicked.
"""
import os

from gi.repository import Gio, GLib

WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"

ITEM_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="ContextMenu"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="Activate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="SecondaryActivate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="Scroll"><arg name="delta" type="i" direction="in"/><arg name="orientation" type="s" direction="in"/></method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus"><arg name="status" type="s"/></signal>
  </interface>
</node>
"""

MENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconThemePath" type="as" access="read"/>
    <method name="GetLayout">
      <arg type="i" name="parentId" direction="in"/>
      <arg type="i" name="recursionDepth" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="u" name="revision" direction="out"/>
      <arg type="(ia{sv}av)" name="layout" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg type="ai" name="ids" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="a(ia{sv})" name="properties" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="name" direction="in"/>
      <arg type="v" name="value" direction="out"/>
    </method>
    <method name="Event">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="eventId" direction="in"/>
      <arg type="v" name="data" direction="in"/>
      <arg type="u" name="timestamp" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg type="a(isvu)" name="events" direction="in"/>
      <arg type="ai" name="idErrors" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg type="i" name="id" direction="in"/>
      <arg type="b" name="needUpdate" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg type="ai" name="ids" direction="in"/>
      <arg type="ai" name="updatesNeeded" direction="out"/>
      <arg type="ai" name="idErrors" direction="out"/>
    </method>
    <signal name="ItemsPropertiesUpdated">
      <arg type="a(ia{sv})" name="updatedProps"/>
      <arg type="a(ias)" name="removedProps"/>
    </signal>
    <signal name="LayoutUpdated">
      <arg type="u" name="revision"/>
      <arg type="i" name="parent"/>
    </signal>
    <signal name="ItemActivationRequested">
      <arg type="i" name="id"/>
      <arg type="u" name="timestamp"/>
    </signal>
  </interface>
</node>
"""


def icon_pixmaps(draw, sizes=(16, 22, 24, 32, 48, 64)):
    """Render draw(cairo_context, size) at several sizes into the
    a(iiay) format of StatusNotifierItem: ARGB32 in network byte order."""
    import cairo
    out = []
    for s in sizes:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, s, s)
        cr = cairo.Context(surf)
        draw(cr, s)
        surf.flush()
        src = bytes(surf.get_data())
        stride = surf.get_stride()
        rows = b"".join(src[y * stride:y * stride + s * 4] for y in range(s))
        # cairo stores native-endian (little endian: B G R A); the tray wants A R G B
        dst = bytearray(len(rows))
        dst[0::4], dst[1::4], dst[2::4], dst[3::4] = rows[3::4], rows[2::4], rows[1::4], rows[0::4]
        out.append((s, s, bytes(dst)))
    return out


class Tray:
    """One tray icon with a menu. Call set_menu() to change the entries."""

    def __init__(self, app_id, title, pixmaps, menu, on_activate=None, tooltip=""):
        self.app_id, self.title, self.pixmaps = app_id, title, pixmaps
        self.tooltip = tooltip
        self.on_activate = on_activate
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self.revision = 1
        self.items = {}
        self.root = {"id": 0, "children": []}
        self.registered = False
        self.error = None
        self.set_menu(menu, signal=False)
        item_info = Gio.DBusNodeInfo.new_for_xml(ITEM_XML).interfaces[0]
        menu_info = Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0]
        self.reg_ids = [
            self._register(ITEM_PATH, item_info, self._item_call, self._item_prop),
            self._register(MENU_PATH, menu_info, self._menu_call, self._menu_prop),
        ]
        self.own_id = Gio.bus_own_name_on_connection(self.bus, self.name, Gio.BusNameOwnerFlags.NONE, None, None)
        # (re-)register whenever a watcher appears, e.g. after plasmashell restarts
        self.watch_id = Gio.bus_watch_name_on_connection(
            self.bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self._watcher_up, self._watcher_down)

    # --- public
    def set_menu(self, menu, signal=True):
        self.items = {}
        counter = [0]

        def build(entries):
            nodes = []
            for e in entries:
                counter[0] += 1
                node = dict(e)
                node["id"] = counter[0]
                node["children"] = build(e.get("children", []))
                node["src"] = e
                self.items[node["id"]] = node
                nodes.append(node)
            return nodes

        self.root = {"id": 0, "children": build(menu), "src": {}}
        self.items[0] = self.root
        if signal:
            self.revision += 1
            self._emit(MENU_PATH, "com.canonical.dbusmenu", "LayoutUpdated",
                       GLib.Variant("(ui)", (self.revision, 0)))

    def set_tooltip(self, text):
        self.tooltip = text
        self._emit(ITEM_PATH, "org.kde.StatusNotifierItem", "NewToolTip", None)

    def close(self):
        Gio.bus_unwatch_name(self.watch_id)
        for rid in self.reg_ids:
            if rid:
                self.bus.unregister_object(rid)
        Gio.bus_unown_name(self.own_id)

    def host_available(self):
        """True if a watcher runs and reports a tray host."""
        try:
            v = self.bus.call_sync(WATCHER, WATCHER_PATH, "org.freedesktop.DBus.Properties", "Get",
                                   GLib.Variant("(ss)", (WATCHER, "IsStatusNotifierHostRegistered")),
                                   GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 2000, None)
            return bool(v.unpack()[0])
        except GLib.Error:
            return False

    # --- D-Bus plumbing
    def _register(self, path, info, call, prop):
        reg = getattr(self.bus, "register_object_with_closures2", None) or self.bus.register_object_with_closures
        return reg(path, info, call, prop, None)

    def _emit(self, path, iface, signal, params):
        try:
            self.bus.emit_signal(None, path, iface, signal, params)
        except GLib.Error:
            pass

    def _watcher_up(self, _bus, _name, _owner):
        def done(bus, res):
            try:
                bus.call_finish(res)
                self.registered, self.error = True, None
            except GLib.Error as e:
                self.registered, self.error = False, e.message
        self.bus.call(WATCHER, WATCHER_PATH, WATCHER, "RegisterStatusNotifierItem",
                      GLib.Variant("(s)", (self.name,)), None, Gio.DBusCallFlags.NONE, 5000, None, done)

    def _watcher_down(self, _bus, _name):
        self.registered = False

    # --- org.kde.StatusNotifierItem
    def _item_prop(self, _conn, _sender, _path, _iface, name):
        values = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", self.app_id),
            "Title": GLib.Variant("s", self.title),
            "Status": GLib.Variant("s", "Active"),
            "WindowId": GLib.Variant("i", 0),
            "IconName": GLib.Variant("s", ""),
            "IconPixmap": GLib.Variant("a(iiay)", self.pixmaps),
            "IconThemePath": GLib.Variant("s", ""),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], self.title, self.tooltip)),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
        }
        return values.get(name)

    def _item_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "Activate" and self.on_activate:
            GLib.idle_add(lambda: self.on_activate() and False)
        invocation.return_value(None)

    # --- com.canonical.dbusmenu
    def _props(self, node):
        if node["id"] == 0:
            return {"children-display": GLib.Variant("s", "submenu")}
        src = node["src"]
        if src.get("separator"):
            return {"type": GLib.Variant("s", "separator")}
        p = {"label": GLib.Variant("s", src.get("label", "")),
             "enabled": GLib.Variant("b", src.get("enabled", True)),
             "visible": GLib.Variant("b", src.get("visible", True))}
        if src.get("radio") or src.get("check"):
            p["toggle-type"] = GLib.Variant("s", "radio" if src.get("radio") else "checkmark")
            p["toggle-state"] = GLib.Variant("i", 1 if src.get("state") else 0)
        if node["children"]:
            p["children-display"] = GLib.Variant("s", "submenu")
        return p

    def _layout(self, node, depth):
        kids = []
        if depth != 0:
            kids = [GLib.Variant("(ia{sv}av)", self._layout(c, depth - 1)) for c in node["children"]]
        return (node["id"], self._props(node), kids)

    def _menu_prop(self, _conn, _sender, _path, _iface, name):
        return {"Version": GLib.Variant("u", 3), "TextDirection": GLib.Variant("s", "ltr"),
                "Status": GLib.Variant("s", "normal"), "IconThemePath": GLib.Variant("as", [])}.get(name)

    def _menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        args = params.unpack()
        if method == "GetLayout":
            node = self.items.get(args[0], self.root)
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self.revision, self._layout(node, args[1]))))
        elif method == "GetGroupProperties":
            ids = args[0] or list(self.items)
            out = [(i, self._props(self.items[i])) for i in ids if i in self.items]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (out,)))
        elif method == "GetProperty":
            node = self.items.get(args[0])
            v = self._props(node).get(args[1]) if node else None
            invocation.return_value(GLib.Variant("(v)", (v or GLib.Variant("s", ""),)))
        elif method == "Event":
            self._event(args[0], args[1])
            invocation.return_value(None)
        elif method == "EventGroup":
            for i, ev, _data, _ts in args[0]:
                self._event(i, ev)
            invocation.return_value(GLib.Variant("(ai)", ([],)))
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        elif method == "AboutToShowGroup":
            invocation.return_value(GLib.Variant("(aiai)", ([], [])))
        else:
            invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

    def _event(self, item_id, event):
        node = self.items.get(item_id)
        if event != "clicked" or not node or not node["src"].get("on"):
            return
        src = node["src"]
        GLib.idle_add(lambda: src["on"](src) and False)
