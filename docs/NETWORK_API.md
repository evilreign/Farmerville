# Client/server contract

The server creates `ReplicatedStorage.Remotes` at startup with:

| Name | Type | Direction | Payload |
|---|---|---|---|
| `Request` | RemoteFunction | client → server | `Request:InvokeServer(action: string, payload: table?) -> Result` |
| `StateChanged` | RemoteEvent | server → client | `(state: PlayerState)` sent on join and whenever anything changes |
| `Notify` | RemoteEvent | server → client | `(message: string, kind: "info" \| "success" \| "error")` |
| `CrateOpened` | RemoteEvent | server → client | `({ crateId, itemId, rarity })` after a crate purchase, for the reveal animation |

Every `Result` is a table with `ok: boolean` and, when `ok` is false, `error: string`
(a short sentence safe to show to the player). Extra fields per action are listed below.

## PlayerState

```lua
{
  coins = number,
  inventory = { [itemId] = count },   -- unplaced items (incl. fence sections) and food portions
  plotId = number?,                    -- 1..12, nil if no free plot
  landTier = number,                   -- 1..11 (Progression.LAND_TIERS)
  barnTier = number,                   -- 1..11 (Progression.BARN_TIERS)
  shopRotation = { endsAt = number, items = { itemId } }, -- endsAt is os.time() seconds
  isStudio = boolean,                  -- true when running in Studio (show dev tools)
}
```

## Actions

| action | payload | extra result fields |
|---|---|---|
| `BuyItem` | `{ itemId, quantity }` | – (decorations must be in the current rotation) |
| `BuyCrate` | `{ crateId }` | `itemId, rarity` |
| `Place` | `{ itemId, cframe }` world CFrame of the model pivot | `uid` |
| `PlaceFence` | `{ itemId, a: Vector3, b: Vector3 }` world points (Y ignored) | `uids` (server splits the run into sections of at most 8 studs and uses one fence item per section) |
| `Move` | `{ uid, cframe }` — `uid = "barn"` moves the barn | – |
| `Store` | `{ uid }` puts a placed item back in the inventory (not the barn) | – |
| `UpgradeLand` | `{}` | – |
| `UpgradeBarn` | `{}` | – |
| `GetEnclosure` | `{ uid }` of any fence section (any plot) | `enclosed: boolean, units: number, areaStuds: number, sections: number, tier: number, fenceName: string, supportsRarity: string` |
| `TeleportHome` | `{}` | – |
| `DevAddCoins` | `{}` Studio only, +100,000 coins | – |

Only the yaw (rotation around Y) of a sent CFrame is kept; items are always upright.
The server checks the item's rotated footprint is inside the unlocked land
square and that it is between the ground and `Progression.MAX_BUILD_HEIGHT`.
Items may overlap and may be stacked on barns, floors or other items.

## Plots in the workspace

```
Workspace.Plots
  Plot_<id>  (Model, attributes: PlotId, OwnerUserId (0 if free), OwnerName, LandTier, LandSize)
    Land     (Folder: the unlocked ground pad, border and corner markers; pad parts have attribute BuildSurface = true)
    Locked   (Folder: the still-locked land visuals)
    Barn     (Model from Models.buildBarn, attributes Uid = "barn", BarnTier)
    Items    (Folder)
      <Model> (from Models.build / Models.buildFence, attributes Uid, ItemId, [FenceLength])
    Sign     (Model: the owner sign at the plot's front)
```

Placed fence sections run along their model's local X axis; the two ends are
`pivot * CFrame.new(±FenceLength/2, 0, 0)`.

## Shops

Shop NPCs live under `Workspace.Pavilion.NPCs`. Each has a `ProximityPrompt`
with attribute `ShopId` (see `src/shared/Config/Shops.luau`). The client listens
to `ProximityPromptService.PromptTriggered` and opens the matching shop window.
