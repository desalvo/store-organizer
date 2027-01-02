# Store Organizer spatial API v1

The web clients and native clients share the same origin and contract. The two optional modules are Warehouse AR (`ar`) and 3D Mapper (`mapper`). The independent `geometry` worker needs Mapper for its operations. Disable a module in Admin to revoke its operations. All spatial endpoints return private, non-cacheable responses.

## Client session

Use the application's HTTPS origin, sign in through the existing interactive login flow in a trusted session and retain its cookie. When using the local form, obtain the hidden `csrf_token` from `GET /login` and submit it with the credentials to `POST /login`. For federated accounts use interactive sign-in. Do not copy cookies to unrelated hosts. A native wrapper can use the same authenticated web view for API calls.

Request `GET /api/spatial/v1/capabilities`. The JSON includes `version`, `csrf`, `ar`, `mapper`, `edit`, `worker.geometry`, `max_bytes`, `units` and `axes`. Send the session cookie and `X-CSRFToken` on every POST and PUT, including read-only resolution. Use `Content-Type: application/json`. Treat login redirects or HTML as expired login and stop. No service credentials are embedded in the mobile client. Only the opt-in stereo worker below accepts two reduced grayscale images. Native room scans stay on the device.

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

## Mobile devices and capture in 0.1.19

At a root HTTPS origin with secure session cookies, the local/LDAP login form accepts an optional `remember_days` value of `7`, `30` or `90` and `device_name`. Empty or unsupported periods use the standard session. The client never extracts the opaque HttpOnly cookie. A subsequent GET can renew the short session up to the absolute deadline. Refresh the CSRF value before submitting any work. The server checks revocation for each application request. To revoke one of your credentials open `GET /profile/devices` and submit its form with CSRF, `uid` and `confirm=1`. Logout invalidates the current device. `SO_DEVICE_LOGIN=0` turns off enrollment and recovery globally. The normal SSO callback does not issue a device cookie.

The native client uses a main-frame link only on the configured origin. On `/reader`, `storeorganizer://scan` returns a code to the active form. Only consultation modes submit immediately. On the admin editor the native bridge accepts legacy dimensions or a capture containing detections with column-major sensor transforms. RoomPlan contributes surfaces and object categories. ARCore contributes planes and the four control points. The mobile bridge cannot publish a shared map without the usual revision check and explicit confirmation.

### POST /api/spatial/v1/worker/stereo

Requires administrator, Mapper and integrated geometry. Send `confirm=true`, `width` and `height` of 96–416 pixels, `left` and `right` as Base64 raw 8-bit grayscale rows, and `wall=[x0,y0,x1,y1]` (opposite corners sorted, pixel coordinates in the left frame, span at least 40 pixels per side). Use a textured, front-facing wall and a parallel translation to the right. Supply `baseline` in metres (0.03–3), `offset` in metres from the wall behind the camera (0–50), and horizontal `fov` in degrees (25–120). Reframe if the wall is obscured. Keep the 512 KiB body limit. No EXIF or full-size originals.

The worker estimates disparity by horizontal patch correspondence. Physical length per pixel is baseline divided by median accepted disparity. Depth includes the offset. A successful response contains `dimensions`, `matches` and `inliers`. HTTP 422 indicates rejected or insufficient image data. HTTP 503 indicates a busy or unavailable worker. Estimates are sensitive to focal calibration, tilt, lens distortion and non-rectangular walls. No mesh reconstruction or persistent tracking.

## Stereo calibration in 0.1.21

POST /api/spatial/v1/worker/stereo accepts the existing data and an optional numeric known_width in metres (0.1–1000). This must span the same horizontal limits as the selected wall. The two images must still be rectified with matching resolution, focal length and exposure. A measured width differing from the stereo estimate by more than 10% of the reference returns 422. Otherwise the worker uses known_width divided by the selection width in pixels as its scale. Offset and field of view still affect depth.

The response adds calibrated, disparity_px (median of retained correspondences) and spread_px (90th percentile absolute deviation from that median). Spread describes agreement between retained points. It gives no bound on camera calibration or room-size errors. The result remains a draft. Android uses seven distinct tracked frames per point, requiring five within 4 cm of their coordinate median in 1.5 s. RoomPlan uses the longest wall to align the frame. The retained object poses can be oblique. These are capture filters. Verify dimensions independently.

## Geometry and history in 0.1.25

A room may include an objects array. Each entry supplies id, name, kind, centre x and z, base y, width, height, depth and yaw in radians from X towards Z. Optional fields include category, confidence, source, scan, original transform, color, manual and texture. Textures are 32 or 80 pixel square RGB samples in base64. Avoid personal information. A PUT replacing a map with objects must include supportsObjects set to true.

Administrator endpoints use the active warehouse and CSRF on writes. POST scans with scan and confirm=true saves a capture independently of the shared plan. GET scans lists saved sources. GET scans/{id} reads one. POST scans/{id}/remove with confirm=true deletes one. A maximum of 100 original captures fits the archive. Review explicit errors before leaving the page.

GET history returns the retention limit and previous revisions, newest first. GET history/{revision} returns an individual plan. POST history/{revision}/restore and POST history/reset require the current revision and confirm=true. Restore writes a new monotonically increasing revision. Reset retains the active revision, original captures and inventory. Admin → 3D Mapper controls retention for all warehouses. The full database backup includes work_records and app_config. Test restoration with the plugin disabled as well as enabled.

## Editable poses and classification (0.1.26)

Object coordinates X and Z describe the centre. A rack uses the minimum X and Z of its unrotated footprint, with yaw in radians around the centre and Y at its base. The legacy defaults are zero yaw and elevation. The rotated footprint must fit in the room. Keep the optional source ID and sensor metadata when converting a detection into a rack or back. Rack levels range from 1 to 16. A renamed detection carries `renamed` so merging a matching observation preserves its name while updating its measurements. A manually edited pose is protected on merge.

The same server map is used in mobile and desktop sessions. A scan is an input to a draft. Saving the map persists the shared revision. View offsets and label filters stay local to the page.
