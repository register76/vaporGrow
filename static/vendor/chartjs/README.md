# Chart.js 4.4.9

VaporGrow uses Chart.js to render local historical telemetry. The browser
loads the pre-minified UMD build from VaporGrow's static file server.

- Upstream project: https://github.com/chartjs/Chart.js
- Official npm tarball: https://registry.npmjs.org/chart.js/-/chart.js-4.4.9.tgz
- Upstream asset: `package/dist/chart.umd.js`
- Local asset: `chart.umd.min.js` (206,670 bytes, copied byte for byte)
- SHA-256: `de315773454b6076b63990bfa05ce5155a37f71992c87d7bb5f9a2ea698697ef`
- License: MIT (see `LICENSE.md` and the original asset header)

The tarball was downloaded over HTTPS and its SHA-512 digest verified against
`dist.integrity` at https://registry.npmjs.org/chart.js/4.4.9:

```text
sha512-EyZ9wWKgpAU0fLJ43YAEIF8sr5F2W3LqbS40ZJyHIner2lY14ufqv2VMp69MAiZ2rpwxEUxEhIH/0U3xyRynxg==
```

The upstream source map identifies bundled `@kurkle/color` 0.3.2. Its MIT
notice in `LICENSE-kurkle-color.md` comes from the official npm tarball,
verified against `dist.integrity` at
https://registry.npmjs.org/@kurkle%2fcolor/0.3.2. The browser does not need
the source map to execute the asset. Registry verification relies on npm's
HTTPS distribution and metadata. The local SHA-256 identifies the vendored
bytes and does not independently authenticate the publisher.

Updates require separate engineering review. Download the approved version
and its metadata from the official registry, compare the tarball SHA-512
digest with `dist.integrity`, and copy the approved UMD file without edits.
Review its source map and notices for bundled dependencies, refresh the
licenses and checksum, and rerun regression and offline browser verification.
