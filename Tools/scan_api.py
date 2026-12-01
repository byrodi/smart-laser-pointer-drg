"""Public local Blueprint scan notifications and world-space cards."""
from drgkit.bp.dsl import ACTOR, GS, KARR, KSL, USERWIDGET, cls, t
from drgkit.bp.hexscan import (
    BAR_LONG, BAR_MID, G, LINEAR, N, S_BOTTOM, S_LEFT, S_RIGHT, S_TOP, S_UNDER_LEFT,
    TEXTURE, TEX_HEX, VECTOR, ZORDER, animate, begin_frame, checked, finish, g_hide_all,
    layer_tree, layer_variables, project,
)
from drgkit.mod import current

ROOT = current().game_path + "API/SLP_"
SOURCE = ROOT + "ScanSource"
LISTENER = ROOT + "ScanListener"
OBSERVER = ROOT + "ScanObserver"
CARD = ROOT + "ScanCard"
STATE = [t("Visible", "bool"), t("TargetActor", "object", ACTOR), t("WorldPoint", "struct", VECTOR)]
RECIPIENT = t("Listener", "object", ACTOR)


def notify(g, listener):
    node = g.uid("notify")
    g.node(node, "message", fn=cls(LISTENER) + ":OnScanChanged")
    g.pins(node, {"self": listener, "Visible": g.v("ScanVisible"), "TargetActor": g.v("ScanActor"),
                  "WorldPoint": g.v("ScanPoint")})
    return node


def register():
    g = G()
    listener = "@entry.Listener"
    supports = g.rv(KSL + ":DoesImplementInterface", TestObject=listener, Interface=cls(LISTENER))
    registered = g.rv(KARR + ":Array_Contains", TargetArray=g.v("Listeners"), ItemToFind=listener)
    new = g.br(g.and_(g.valid(listener), g.and_(supports, g.not_(registered))))
    g.flow("entry", new, g.f(KARR + ":Array_Add", TargetArray=g.v("Listeners"), NewItem=listener),
           notify(g, listener))
    return g.data()


def unregister():
    g = G()
    g.flow("entry", g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Listeners"), Item="@entry.Listener"))
    return g.data()


def publish():
    g = G()
    # A committed lock may replace another visible target. Duplicate closes are silent.
    changed = g.br(g.or_("@entry.Visible", g.v("ScanVisible")))
    snapshot = g.f("SnapshotListeners")
    loop, listener, _ = g.each("@%s.Recipients" % snapshot)
    current = g.br(g.ieq("@%s.Version" % snapshot, g.v("ScanRevision")))
    live = g.br(g.valid(listener))
    registered = g.br(g.rv(KARR + ":Array_Contains", TargetArray=g.v("Listeners"), ItemToFind=listener))
    g.flow("entry", changed, g.put("ScanVisible", "@entry.Visible"), g.put("ScanActor", "@entry.TargetActor"),
           g.put("ScanPoint", "@entry.WorldPoint"), g.put("ScanRevision", g.k("Add_IntInt", A=g.v("ScanRevision"), B="1")),
           snapshot, loop + ".Exec")
    # A callback can unsubscribe itself or another listener. Iterate a stable copy.
    g.flow(loop + ".LoopBody", current, live, registered, notify(g, listener))
    g.flow(live + ".else", g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Listeners"), Item=listener))
    return g.data()


def hook_assets():
    snapshot = G()
    snapshot.pins("result", {"Recipients": snapshot.v("Listeners"), "Version": snapshot.v("ScanRevision")})
    snapshot.flow("entry", "result")
    return [
        {"kind": "interface", "path": LISTENER, "functions": [{"name": "OnScanChanged", "inputs": STATE}]},
        {"kind": "blueprint", "path": SOURCE, "parent": ACTOR,
         "variables": [t("Listeners", "object", ACTOR, array=True), t("ScanRevision", "int"),
                       t("ScanVisible", "bool"), t("ScanActor", "object", ACTOR),
                       t("ScanPoint", "struct", VECTOR)],
         "functions": [{"name": "RegisterListener", "inputs": [RECIPIENT]},
                       {"name": "UnregisterListener", "inputs": [RECIPIENT]},
                       {"name": "PublishScan", "inputs": STATE},
                       {"name": "SnapshotListeners", "outputs": [t("Recipients", "object", ACTOR, array=True),
                                                                 t("Version", "int")]}],
         "graphs": checked({"RegisterListener": register(), "UnregisterListener": unregister(),
                            "SnapshotListeners": snapshot.data(), "PublishScan": publish()})},
    ]


def observer_asset():
    """An optional consumer adapter can inherit this actor and implement OnScanChanged."""
    g = G()
    g.node("begin", "event", name="ReceiveBeginPlay", **{"class": ACTOR})
    g.node("end", "event", name="ReceiveEndPlay", **{"class": ACTOR})

    def source_call(event, function):
        lookup = g.f(GS + ":GetActorOfClass", ActorClass=cls(SOURCE))
        cast, source = g.cast_to(cls(SOURCE), "@%s.ReturnValue" % lookup)
        g.flow(event, lookup, cast, g.f(cls(SOURCE) + ":" + function, target=source, Listener=g.me()))

    source_call("begin", "RegisterListener")
    source_call("end", "UnregisterListener")
    return {"kind": "blueprint", "path": OBSERVER, "parent": ACTOR, "interfaces": [cls(LISTENER)],
            "graphs": checked({"EventGraph": g.data()})}


def register_existing(g, start):
    """Handle adapter actors whose BeginPlay ran before the mod loader spawned the scan source."""
    find = g.f(GS + ":GetAllActorsOfClass", ActorClass=cls(OBSERVER))
    loop, actor, _ = g.each("@%s.OutActors" % find)
    g.flow(start, find, loop + ".Exec")
    g.flow(loop + ".LoopBody", g.f("RegisterListener", Listener=actor))
    return loop + ".Completed"


def show_card(item):
    g = G()
    shown = g.br(g.rv(USERWIDGET + ":IsInViewport", target=g.me()))
    add = g.f(USERWIDGET + ":AddToViewport", target=g.me(), ZOrder=str(ZORDER))
    reset = g.f("HideAll")
    g.flow("entry", shown, reset)
    g.flow(shown + ".else", add, reset)
    g.flow(reset, *[g.put("Show%d" % i, "false") for i in range(N)],
           g.put("Anchor", "@entry.WorldPoint"), g.put("Age", "0"), g.put("Snap", "true"),
           g.put("Locked", "true"), g.put("HasInfo", "true"),
           *finish(g, cls(item), S_TOP, title="@entry.Title", bar=BAR_LONG),
           g.put("Show%d" % S_TOP, g.not_(g.text_empty("@entry.Title"))), g.set_vis_self("HitTestInvisible"))
    return g.data()


FIELD_SLOTS = (S_LEFT, S_RIGHT, S_BOTTOM, S_UNDER_LEFT)


def set_field(item):
    g = G()
    g.node("slot", "switchint", n=len(FIELD_SLOTS), start=0)
    g.pins("slot", {"Selection": "@entry.Field"})
    g.flow("entry", "slot")
    # Blueprint leaves an unconnected colour pin transparent. Use white in that case.
    g.node("tint", "select", n=2, index="bool", type={"type": "struct", "class": LINEAR})
    g.pins("tint", {"Index": g.fgt(g.brk(LINEAR, "@entry.Accent", "A"), "0"),
                    "Option 0": "(R=1,G=1,B=1,A=1)", "Option 1": "@entry.Accent"})
    tint = "@tint.ReturnValue"
    for field, station in enumerate(FIELD_SLOTS):
        icon = g.valid("@entry.Icon")
        with_icon = g.br(icon)
        tile = g.f(cls(item) + ":SetTile", target=g.v("Item%d" % station), Index="0",
                   Icon="@entry.Icon", Tint=tint)
        content = g.any_(icon, g.not_(g.text_empty("@entry.Label")), g.not_(g.text_empty("@entry.Value")))
        steps = finish(g, cls(item), station, title="@entry.Label", head="@entry.Value", accent=tint,
                       count=g.k("SelectInt", A="1", B="0", bPickA=icon), bar=BAR_MID)
        g.flow("slot.%d" % field, with_icon, tile, *steps, g.put("Show%d" % station, content))
        g.flow(with_icon + ".else", steps[0])
    return g.data()


def card_events():
    g = G()
    g.node("init", "event", name="OnInitialized", **{"class": USERWIDGET})
    path = g.rv(KSL + ":MakeSoftObjectPath", PathString=TEX_HEX)
    load = g.f(KSL + ":LoadAsset", Asset=g.rv(KSL + ":Conv_SoftObjPathToSoftObjRef", SoftObjectPath=path))
    g.node("loaded", "customevent", name="OutlineReady", signature=KSL + ":LoadAsset:OnLoaded")
    g.link("loaded.OutputDelegate", load + ".OnLoaded")
    cast, texture = g.cast_to(TEXTURE, "@loaded.Loaded")
    g.flow("init", load)
    g.flow("loaded", cast, g.set_image("Ret", texture), g.set_image("Ping", texture), g.put("HasHex", "true"))

    g.node("tick", "event", name="Tick", **{"class": USERWIDGET})
    first, in_front = project(g, "@tick.MyGeometry")
    g.flow("tick", *begin_frame(g, "@tick.InDeltaTime"), g.put("Age", g.fadd(g.v("Age"), g.v("Dt"))), first)
    animate(g, in_front)
    # Keep tracking a point that passes behind the camera. Hide once and snap back on its return.
    hide = g.br(g.not_(g.v("Snap")))
    g.flow(in_front + ".else", hide, g.f("HideAll"), g.put("Snap", "true"))
    return g.data()


def card_asset(item):
    move, close = G(), G()
    move.flow("entry", move.put("Anchor", "@entry.WorldPoint"))
    close.flow("entry", close.put("Locked", "false"), close.set_vis_self("Collapsed"),
               close.f("/Script/UMG.Widget:RemoveFromParent", target=close.me()))
    point = t("WorldPoint", "struct", VECTOR)
    return {"kind": "widget", "path": CARD, "parent": USERWIDGET, "tree": layer_tree(cls(item)),
            "variables": layer_variables(), "class_defaults": {"Visibility": "Collapsed"},
            "functions": [{"name": "ShowCard", "inputs": [point, t("Title", "text")]},
                          {"name": "SetField", "inputs": [t("Field", "int"), t("Label", "text"), t("Value", "text"),
                                                        t("Icon", "object", TEXTURE), t("Accent", "struct", LINEAR)]},
                          {"name": "MoveCard", "inputs": [point]}, {"name": "CloseCard"}, {"name": "HideAll"}],
            "graphs": checked({"ShowCard": show_card(item), "SetField": set_field(item), "MoveCard": move.data(),
                               "CloseCard": close.data(), "HideAll": g_hide_all(), "EventGraph": card_events()})}
