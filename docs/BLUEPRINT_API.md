# Smart Laser Pointer Blueprint API

Use the scan observer to react to the local player's laser scan. Use the card widget to display your own data at a world position. Each player runs these Blueprints locally.

## Set up the editor

Use the UE 4.27 DRG modding project. The editor Blueprints are in [Content/_SmartLaserPointer](../Content/_SmartLaserPointer). Keep their original package paths. In the Content Browser, select the API assets and use **Asset Actions → Migrate** into the other editor project's Content directory. Include their dependencies, including the scan item widget. Package only your own mod folder for distribution. Smart Laser Pointer supplies the API assets at runtime.

For optional integration, keep references to these assets inside a dedicated adapter Blueprint. In your main mod, use **Async Load Class Asset** with a soft class reference to `/Game/_SmartLaserPointer/API/SLP_ScanObserver.SLP_ScanObserver_C`. On success, soft-load your own adapter class and spawn it once for the local world. Keep the adapter reference as an Actor. If the class is absent, skip the integration. A typed variable, cast node or hard class literal in the main mod would load the dependency early. This check also handles older Smart Laser Pointer installations.

## Listen to the scan

1. Create an Actor Blueprint derived from **SLP_ScanObserver** in your mod folder.
2. In its Event Graph add **Event On Scan Changed**. If your adapter overrides BeginPlay or EndPlay, call the parent implementation.
3. Spawn one instance per local world. The observer registers at startup in either mod load order. Registration delivers the current state immediately. Destroying the observer ends the subscription.

| Event pin | Meaning |
| --- | --- |
| Visible | True when a scan opens or acquires a target. False after the card disappears, including settings changes and teardown. An observer subscribing while idle also receives false. |
| Target Actor | The scanned actor when applicable. Terrain veins have an empty actor pin. |
| World Point | The laser impact point in world centimetres at acquisition. A closed scan has an empty actor and a zero vector. |

For a waypoint mod, restore any label you dimmed on the previous event. When Visible is true, match Target Actor to an attached waypoint, or use the nearest waypoint to World Point for terrain. Dim its label until the next event. A target change can deliver two visible events in succession. Movement of the pointer within the same lock does not send frame updates.

An adapter that already has an Actor parent can implement **SLP_ScanListener** directly. Obtain the level's **SLP_ScanSource** once it exists, then call **Register Listener** with self. Call **Unregister Listener** when done. A repeat registration on the same source is idempotent.

## Display a card

1. **Create Widget** of class **SLP_ScanCard**, with the local player controller as Owning Player. Keep the returned widget.
2. Call **Show Card** with World Point and Title. This adds the card to the viewport, starts the opening animation and clears previous fields.
3. Call **Set Field** once for each fact. Pass a field index, label, value, optional Texture2D icon and accent colour. The default tint is white. Setting a field again replaces it. Empty label, value and icon clear it.
4. Use **Move Card** to follow a moving target without restarting the animation. **Close Card** removes the widget from the viewport. The same instance can be shown again.

| Field | Position |
| --- | --- |
| 0 | Left |
| 1 | Right |
| 2 | Below the hexagon |
| 3 | Below the left field |

The card manages its own projection and animation. Create one instance per independent overlay. Its caller owns its target, visibility rules and lifetime. Scan notifications describe Smart Laser Pointer's own laser scan. Showing a consumer card does not emit a scan notification.

The [Dwarf Builds example](../Tools/examples/dwarf_builds_card.py) uses the player name as the card title, the class description and icon in the left field, and the primary weapon and upgrade choices in the right field when build data is available. The [headless test](../Tools/scan_api_test.py) compiles the consumer against the public classes and checks its widget contents when Dwarf Builds editor assets are present.
