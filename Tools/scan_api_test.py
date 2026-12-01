"""Exercise the public Blueprint API through saved assets in a headless world."""
import json
import sys

from drgkit import config
from drgkit.bp.dsl import ACTOR, KSTR, WBL, cls, t, write_spec
from drgkit.bp.hexscan import G, VECTOR
from drgkit.mod import current

import scan_api as api

ROOT = current().game_path
PROBE = ROOT + "Test/Observer"


def fixture():
    events = G()
    events.node("changed", "event", name="OnScanChanged", **{"class": cls(api.LISTENER)})
    visible = events.br("@changed.Visible")
    for pin, symbol in ((visible, "+"), (visible + ".else", "-")):
        events.flow(pin, events.put("History", events.rv(KSTR + ":Concat_StrStr", A=events.v("History"), B=symbol)))
    events.flow("changed", events.put("LastPoint", "@changed.WorldPoint"),
                events.put("LastActor", "@changed.TargetActor"), visible)

    scan = cls(ROOT + "UI/SLP_Scan")
    create, connect = G(), G()
    widget = create.f(WBL + ":Create", WidgetType=cls(api.CARD))
    cast, card = create.cast_to(cls(api.CARD), "@%s.ReturnValue" % widget)
    create.flow("entry", widget, cast, create.put("Card", card))
    widget = connect.f(WBL + ":Create", WidgetType=scan)
    cast, layer = connect.cast_to(scan, "@%s.ReturnValue" % widget)
    connect.flow("entry", widget, cast, connect.put("ScanSource", "@entry.Source", scan, layer),
                 connect.put("Layer", layer))
    return {"kind": "blueprint", "path": PROBE, "parent": cls(api.OBSERVER), "transient": True,
            "variables": [t("History", "string"), t("LastPoint", "struct", VECTOR), t("LastActor", "object", ACTOR),
                          t("Card", "object", cls(api.CARD)), t("Layer", "object", scan)],
            "functions": [{"name": "CreateCard"}, {"name": "ConnectScan", "inputs": [
                t("Source", "object", cls(api.SOURCE))]}],
            "graphs": {"EventGraph": events.data(), "CreateCard": create.data(), "ConnectScan": connect.data()}}


def call(name, **args):
    return {"call": name, "args": args}


def read(name, *fields):
    return {"print": name, "fields": list(fields)}


def tests():
    def spawn(path, name):
        return {"spawn": cls(path), "as": name}

    return [spawn(PROBE, "early"), spawn(ROOT + "InitCave", "source"),
            call("source.RegisterListener", Listener="@early"),
            call("source.PublishScan", Visible="true", TargetActor="@early", WorldPoint="(X=10,Y=0,Z=0)"),
            spawn(PROBE, "late"), read("late", "LastPoint", "LastActor"),
            call("source.PublishScan", Visible="true", WorldPoint="(X=42,Y=7,Z=1)"),
            call("source.UnregisterListener", Listener="@early"), call("source.PublishScan"),
            call("source.PublishScan"), read("early", "History", "LastPoint", "LastActor"), read("late", "History"),
            call("late.CreateCard"), {"get": "late.Card", "as": "card"},
            call("card.ShowCard", Title="Scout", WorldPoint="(X=123,Y=4,Z=5)"),
            call("card.SetField", Field="0", Label="Primary", Value="Deepcore GK2", Accent="(R=1,G=1,B=1,A=1)"),
            call("card.SetField", Field="99", Label="Out of range"), read("card", "Show0", "Show2"),
            {"get": "card.Item0", "as": "field"}, {"get": "field.Head", "as": "value"}, read("value", "Text"),
            call("card.MoveCard", WorldPoint="(X=44,Y=5,Z=2)"), read("card", "Anchor"),
            call("card.CloseCard"), read("card", "Visibility", "Locked"),
            call("card.ShowCard", Title="Again"), {"get": "late.Card", "as": "reopened"},
            read("reopened", "Visibility", "Locked", "Show0", "Show2"),
            spawn(PROBE, "teardown"), call("teardown.ConnectScan", Source="@source"),
            {"get": "teardown.Layer", "as": "scan"}, call("source.PublishScan", Visible="true", TargetActor="@late"),
            call("scan.Configure", NewActive="false"), call("scan.HideAll"), call("source.PublishScan", Visible="true"),
            {"destroy": "source"}, read("teardown", "History")]


def expected():
    values = {"early.History": "-++", "teardown.History": "-+-+-", "late.History": "++-", "early.LastActor": "None",
              "card.Show0": "True", "card.Show2": "True", "card.Locked": "False", "card.Visibility": "Collapsed",
              "reopened.Locked": "True", "reopened.Visibility": "HitTestInvisible", "reopened.Show0": "False",
              "reopened.Show2": "True"}
    rows = [{"line": "TEST %s = " % key, "equals": value} for key, value in values.items()]
    for key, value in (("late.LastActor", "Observer_C"), ("late.LastPoint", "X=10."),
                       ("early.LastPoint", "X=42."), ("card.Anchor", "X=44."), ("value.Text", "Deepcore GK2")):
        rows.append({"line": "TEST %s = " % key, "contains": value})
    return rows


if __name__ == "__main__":
    out = sys.argv[1]
    fixtures, steps, checks = [fixture()], tests(), expected()
    if (config.UE_CONTENT / "_DwarfBuilds" / "DB_Data.uasset").is_file():
        from examples import dwarf_builds_card as db

        # DB_Data.BeginPlay loads shipping-only textures. Its data functions run in this world.
        quiet = G()
        quiet.node("begin", "event", name="ReceiveBeginPlay", **{"class": ACTOR})
        test_data = ROOT + "Test/BuildData"
        fixtures.extend([db.asset(), {"kind": "blueprint", "path": test_data, "parent": db.DATA, "transient": True,
                                      "graphs": {"EventGraph": quiet.data()}}])
        # A player still choosing a class exercises the real DB_Data fallback in the empty test world.
        steps.extend([{"spawn": cls(test_data), "as": "data"}, {"spawn": db.PLAYER_STATE, "as": "player"},
                      {"spawn": cls(db.EXAMPLE), "as": "example"},
                      {"props": "player", "values": {"PlayerNamePrivate": "Test Scout"}},
                      call("example.ShowBuild", Data="@data", Player="@player", BuildCode="DB1:S:2-21221-3",
                           WorldPoint="(X=80,Y=0,Z=1)"),
                      {"get": "example.BuildCard", "as": "buildCard"}, read("buildCard", "Show0", "Show2"),
                      {"get": "buildCard.Item0", "as": "profile"}, {"get": "profile.Title", "as": "subtitle"},
                      {"get": "buildCard.Item2", "as": "heading"}, {"get": "heading.Title", "as": "playerName"},
                      read("subtitle", "Text"), read("playerName", "Text")])
        for key, value in (("buildCard.Show0", "True"), ("buildCard.Show2", "True"),
                           ('subtitle.Text', 'INVTEXT("SELECTING CLASS")'), ('playerName.Text', 'INVTEXT("Test Scout")')):
            checks.append({"line": "TEST %s = " % key, "equals": value})
    write_spec(fixtures + [{"kind": "worldtest", "steps": steps}], out)
    with open(out + ".expect.json", "w", encoding="utf-8") as file:
        json.dump(checks, file)
