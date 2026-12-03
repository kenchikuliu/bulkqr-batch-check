# Component and fixture provenance

The Python checker and local Node decoder wrapper come from BulkQR's existing local batch-check tool. Packaging version 1.0.1 corrects the jsQR license description and adds standalone documentation; it does not change the checking algorithm.

`vendor/jsQR.js` and its license match the official jsqr 1.4.0 npm archive. The component uses Apache-2.0. It was previously described incorrectly as MIT in local package documentation; the copied license itself was already Apache-2.0.

`examples/input.csv` contains three synthetic records with public `example.com` targets. `examples/synthetic-output.zip` contains their three previously saved QR PNGs. No new codes or customer files were created for this package.

The fixture demonstrates row, filename and payload correspondence. It does not establish account entitlement, a 300-record production export, print layout or physical scanning. No internal reports, credentials, customer correspondence or real customer datasets are included.
