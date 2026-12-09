"""The bar's arrangement as the editors change it (no GTK here, so it can be tested alone).

Both editors use one LayoutModel: the edit mode on the bar (editmode.py) and the list
window (customize.py). It holds the layers (layer -> module ids, left to right), the hidden
modules, each module's size factor and whether the statues show, and it keeps the rules:
  - a "locked" module stays in its layer and cannot be hidden (every layer keeps its way
    back to the others and to the settings);
  - a "pc" module (PC edition only) does not exist in the AppImage and Windows editions;
  - sizes are factors on the automatic width, SIZE_MIN..SIZE_MAX, on a 5 % raster.
Every change can be undone (up to UNDO_MAX steps). on_apply(model) is called after each
change that should reach the bar; listeners are told so both editors stay in step.
"""

HIDDEN = "hidden"
UNDO_MAX = 30
SIZE_STEP = 0.05


class LayoutModel:
    def __init__(self, modules, layers, default_layout, lay, hidden, sizes, statues,
                 standalone=False, size_min=0.5, size_max=2.0, on_apply=None):
        self.modules = modules
        self.layer_keys = [k for k, _label in layers]
        self.default_layout = default_layout
        self.standalone = standalone
        self.size_min, self.size_max = size_min, size_max
        self.on_apply = on_apply
        self.lay = {k: [m for m in lay.get(k, []) if self.exists(m)] for k in self.layer_keys}
        placed = {m for ids in self.lay.values() for m in ids}
        self.lay[HIDDEN] = [m for m in hidden if self.exists(m) and m not in placed]
        self.sizes = {m: self.snap(sizes.get(m, 1.0)) for m in modules}
        self.statues = bool(statues)
        self.undo_stack = []
        self.listeners = []

    # --- reading
    def exists(self, mid):
        m = self.modules.get(mid)
        return m is not None and not (m.get("pc") and self.standalone)

    def key_of(self, mid):
        for key, ids in self.lay.items():
            if mid in ids:
                return key
        return None

    def locked(self, mid):
        return self.modules[mid].get("locked")

    def can_move(self, mid, to):
        """May mid go into `to` (a layer or HIDDEN)?"""
        if not self.exists(mid) or to not in self.lay:
            return False
        lk = self.locked(mid)
        return not lk or to == lk

    def layers_only(self):
        return {k: list(self.lay[k]) for k in self.layer_keys}

    def can_undo(self):
        return bool(self.undo_stack)

    # --- changing
    def state(self):
        return ({k: list(v) for k, v in self.lay.items()}, dict(self.sizes), self.statues)

    def remember(self):
        """Keep the state before a change, for undo()."""
        self.undo_stack.append(self.state())
        del self.undo_stack[:-UNDO_MAX]

    def move(self, mid, to, index=None, record=True):
        """mid into `to` at `index` (None: at the end). Returns True if something changed."""
        if not self.can_move(mid, to):
            return False
        frm = self.key_of(mid)
        if frm is None:
            return False
        old = self.lay[frm].index(mid)
        if frm == to and index is not None:
            if index > old:
                index -= 1
            if index == old:
                return False
        if record:
            self.remember()
        self.lay[frm].remove(mid)
        dest = self.lay[to]
        dest.insert(len(dest) if index is None else max(0, min(index, len(dest))), mid)
        self.changed()
        return True

    def hide(self, mid):
        return self.move(mid, HIDDEN)

    def shift(self, mid, delta):
        """One place left (-1) or right (+1) within its layer."""
        key = self.key_of(mid)
        if key is None:
            return False
        ids = self.lay[key]
        i = ids.index(mid)
        j = i + delta
        if not 0 <= j < len(ids):
            return False
        self.remember()
        ids[i], ids[j] = ids[j], ids[i]
        self.changed()
        return True

    def snap(self, factor):
        try:
            f = float(factor)
        except (TypeError, ValueError):
            f = 1.0
        f = round(f / SIZE_STEP) * SIZE_STEP
        return round(max(self.size_min, min(self.size_max, f)), 2)

    def set_size(self, mid, factor, record=True, notify=True):
        """The width factor of mid (snapped to 5 %). Returns True if it changed."""
        f = self.snap(factor)
        if abs(f - self.sizes.get(mid, 1.0)) < 1e-9:
            return False
        if record:
            self.remember()
        self.sizes[mid] = f
        if notify:
            self.changed()
        return True

    def set_statues(self, on):
        if bool(on) == self.statues:
            return False
        self.remember()
        self.statues = bool(on)
        self.changed()
        return True

    def reset(self):
        """The default arrangement, all sizes 100 %, statues on."""
        self.remember()
        self.lay = {k: [m for m in self.default_layout.get(k, []) if self.exists(m)] for k in self.layer_keys}
        placed = {m for ids in self.lay.values() for m in ids}
        self.lay[HIDDEN] = [m for m in self.modules if self.exists(m) and m not in placed]
        self.sizes = {m: 1.0 for m in self.modules}
        self.statues = True
        self.changed()

    def undo(self):
        if not self.undo_stack:
            return False
        lay, sizes, statues = self.undo_stack.pop()
        self.lay, self.sizes, self.statues = lay, sizes, statues
        self.changed()
        return True

    def changed(self):
        if self.on_apply:
            self.on_apply(self)
        for fn in list(self.listeners):
            fn(self)
