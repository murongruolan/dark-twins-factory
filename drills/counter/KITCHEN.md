# Change: kitchen board

Compatibility policy for this release: keeping prior tests intact means retaining every test and all prior checks. Where an exact expected response object needs the newly required field, extend that expectation with the new field and value only. Do not remove or relax assertions. Add separate coverage for new behavior.

Add a staff view at /kitchen and a visible link "Kitchen" on the existing guest page. This remains a local single-event demo. Preserve all previous functionality, data, browser receipts and tests. No accounts. Use the same visual identity and support both target viewport sizes.

GET /api/kitchen returns {"orders":[...]} with all active orders in ascending numeric ID order. Show each pickup number, guest name, quantity, note and readiness, with active order count and total active meals. Render text literally. Never expose order keys. A "Refresh" button updates the list, counts and empty state without reloading the document. Provide usable error recovery. Cancelled orders must disappear on refresh.

On each row, "Mark ready" sets ready to true; "Reopen" sets it to false. PUT /api/orders/ID/ready accepts exactly {"ready":boolean}, returns 200 and the updated order. Invalid body 400, unknown positive id 404, cancelled 409, JSON errors with no changes. Use absolute values, not toggles. All successful order responses include boolean ready. Existing and new orders default false. Persist across restarts, note edits and key replay. Do not alter stock, cancellation or note semantics. The guest must see the current readiness on the active receipt after refresh. Update instructions and regression coverage.
