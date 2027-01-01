# Store Organizer spatial API v1

The web clients and future native clients share the same origin and contract. The two optional modules are Warehouse AR (`ar`) and 3D Mapper (`mapper`). The independent `geometry` worker needs Mapper for its operations. Disable a module in Admin to revoke its operations. All spatial endpoints return private, non-cacheable responses.

## Client session

Use the application's HTTPS origin, sign in through the existing interactive login flow in a trusted session and retain its cookie. When using the local form, obtain the hidden `csrf_token` from `GET /login` and submit it with the credentials to `POST /login`. For federated accounts use interactive sign-in. Do not copy cookies to unrelated hosts. A native wrapper can use the same authenticated web view for API calls.

Request `GET /api/spatial/v1/capabilities`. The JSON includes `version`, `csrf`, `ar`, `mapper`, `edit`, `worker.geometry`, `max_bytes`, `units` and `axes`. Send the session cookie and `X-CSRFToken` on every POST and PUT, including read-only resolution. Use `Content-Type: application/json`. Treat login redirects or HTML as expired login and stop. No service credentials are embedded in the mobile client. Raw LiDAR frames, proprietary scans, biometric data and camera images have no upload endpoint here.

## Routes

Paths below are relative to `/api/spatial/v1/`. The spatial payload limit is 524288 bytes, including the envelope. Send Content-Length. Input errors may be HTML or JSON. Check HTTP status before decoding a body.

| Request | Requires | Result |
| --- | --- | --- |
| GET `locations` | AR or Mapper | `locations[]` with stable uid, label, units, lots and URL |
| POST `resolve` with `{"codes":["SOL:1","..."]}` | AR or Mapper | `results[]` in input order. Unknown or ambiguous codes produce null. Up to 12 location codes of 4096 characters each. Each resolved entry includes stocked items with names, item codes, units, local images, article URLs and batch counts |
| POST `find` with `{"q":"P2"}` | AR or Mapper | `matches` keyed by location UID, with arrays of item codes. Retains conflicts across item identifiers |
| GET `map` | Mapper | Current `revision` and `plan`. An empty map starts at revision 0 |
| POST `preview` with `{"plan":…}` | Mapper admin | Validated normalized plan. Does not publish changes |
| PUT `map` with `{"revision":0,"confirm":true,"plan":…}` | Mapper admin | Whole shared map and new revision. Ask the user to confirm the displayed changes first |
| POST `worker/grid` with `{}` | Mapper admin, geometry, 2D map | Draft from positioned cells. Each cell represents one metre, with points at one metre high. Review before publishing |
| POST `worker/glb` with `{"plan":…}` | Mapper admin, geometry | Download `model/gltf-binary`. Building and floor nodes contain room nodes and mesh instances. Location nodes have `extras.uid` |

Responses include 400 for invalid input or CSRF, 403 for disabled features or insufficient role, 409 for stale revisions, 413 for missing/oversized length, and 503 for worker contention or timeouts. Never auto-replay a stale update. Read the new revision, merge locally, preview and confirm again. No spatial route modifies inventory.

## Normalized scan

Use a right-handed coordinate system in metres. X points right, Y is up, and Z points toward the viewer when facing the back wall. Normalize the capture on the device. Fit axis-aligned rectangular rooms, convert transforms into a common building frame, and split complex spaces when necessary. The current model is schematic. It does not carry raw mesh geometry, openings or device-specific tracking anchors.

Each building and floor pair has one signed `elevation`. Use different elevations for different floors within a building. The room origin is its back left floor corner at building coordinates `[x,elevation,z]`. Shelf positions use the back left bottom corner relative to the room. Marker centres are also room-relative. Resolve each physical marker to an existing UID before submission. A UID may appear once in the entire plan, even across buildings. A removed location is filtered out of the active view. Moving a marker never transfers a lot.

Example preview request body, replacing the example UID with an existing location.

```json
{
  "plan": {
    "version": 1,
    "units": "m",
    "rooms": [
      {
        "id": "A-B1-01", "building": "A", "floor": "B1", "elevation": -3.2,
        "name": "Storage", "x": 0, "z": 0, "width": 6, "depth": 4, "height": 3,
        "shelves": [{"name": "S1", "x": 0, "z": 0, "width": 2, "depth": 0.6, "height": 2, "levels": 4}],
        "anchors": [{"uid": "00000000000000000000000000000001", "x": 0.8, "y": 1, "z": 0.6}]
      },
      {
        "id": "A-00-01", "building": "A", "floor": "0", "elevation": 0,
        "name": "Lab", "x": 0, "z": 0, "width": 6, "depth": 5, "height": 3,
        "shelves": [], "anchors": []
      }
    ]
  }
}
```

The web import button accepts the inner `plan` object. Limits are 128 rooms, 512 shelves, 2048 anchors overall, up to 128 shelves and 1024 anchors in one room, and 1–16 levels per shelf. Room IDs are unique ASCII letters, digits, hyphens or underscores, up to 64 characters. Names are up to 80 printable characters. Room dimensions range from 0.1 to 1000 m. Elevations range from −1000 to 10000 m. Position X and Z within ±10000 m. Keep shelves and anchors inside their room.

## Operations

The optional Linux worker is bundled with the application. Admins can enable, disable, uninstall or reinstall it in Plugins. Operations are short synchronous tasks with a non-blocking file lock, one process at a time per container, 3 CPU seconds, 6 seconds wall time and 128 MiB of address space. There are no additional services or queues. GLB downloads and unsaved browser drafts are ephemeral. The durable plan lives in `work_records` and is included in the administrative ZIP.

The local QR fallback is jsQR 1.4.0, sourced from `https://registry.npmjs.org/jsqr/-/jsqr-1.4.0.tgz`, verified with npm integrity `sha512-dxLob7q65Xg2DvstYkRpkYtmKm2sPJ9oFhrhmudT1dZvNFFTlroai3AWSpLey/w5vMcLBXRgOJsbXpdN9HzU/A==`. See the [license](../app/static/vendor/jsqr/LICENSE).
