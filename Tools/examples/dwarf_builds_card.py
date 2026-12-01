"""An external Blueprint actor displays a Dwarf Builds loadout using the public card."""
from drgkit.bp.dsl import ACTOR, KTXT, WBL, cls, t
from drgkit.bp.hexscan import G, VECTOR

from scan_api import CARD

DATA = cls("/Game/_DwarfBuilds/DB_Data")
PLAYER_STATE = "/Script/FSD.FSDPlayerState"
EXAMPLE = "/Game/ScanCardExample/BuildCardExample"


def asset():
    g = G()
    new_card = g.f(WBL + ":Create", WidgetType=cls(CARD))
    cast, card = g.cast_to(cls(CARD), "@%s.ReturnValue" % new_card)
    header = g.f(DATA + ":HeaderOf", target="@entry.Data", Player="@entry.Player")

    def text(node, pin):
        return g.rv(KTXT + ":Conv_StringToText", InString="@%s.%s" % (node, pin))

    exists = g.br(g.valid(g.v("BuildCard")))
    g.flow("entry", g.br(g.valid("@entry.Data")), exists, header)
    g.flow(exists + ".else", new_card, cast, g.put("BuildCard", card), header)
    opened = g.f(cls(CARD) + ":ShowCard", target=g.v("BuildCard"), WorldPoint="@entry.WorldPoint",
                 Title=text(header, "Name"))
    profile = g.f(cls(CARD) + ":SetField", target=g.v("BuildCard"), Field="0", Label=text(header, "Sub"),
                  Icon="@%s.Icon" % header, Accent="@%s.Color" % header)
    primary = g.f(DATA + ":DecodeSlot", target="@entry.Data", Code="@entry.BuildCode", Slot="0")
    known = g.br("@%s.Found" % primary)
    item = g.f(DATA + ":ItemVisual", target="@entry.Data", Item="@%s.Item" % primary)
    weapon = g.f(cls(CARD) + ":SetField", target=g.v("BuildCard"), Field="1", Label="@%s.Name" % item,
                 Value=text(primary, "Digits"), Icon="@%s.Line" % item, Accent="@%s.Color" % header)
    g.flow(header, opened, profile, primary, known, item, weapon)

    return {"kind": "blueprint", "path": EXAMPLE, "parent": ACTOR, "transient": True,
            "variables": [t("BuildCard", "object", cls(CARD))],
            "functions": [{"name": "ShowBuild", "inputs": [t("Data", "object", DATA), t("Player", "object", PLAYER_STATE),
                                                           t("BuildCode", "string"), t("WorldPoint", "struct", VECTOR)]}],
            "graphs": {"ShowBuild": g.data()}}
