# VaporGrow VG-CTRL-001 • Rev A prototype

Ordered from JLCPCB on December 15, 2026. Five bare boards with black solder mask, white silkscreen and lead-free HASL. Assembly and bench validation are pending.

![Front of the carrier](Preview.png)

![Rear of the carrier](Rear.png)

## Fabrication archive

[Original fabrication ZIP](VG-CTRL-001-RevA-Gerbers.zip) · [Schematic](Schematic.pdf) · [Fit template](Fit.pdf) · [Parts list](BOM.csv)

The fab directory contains the nine files from the ZIP. Run `sha256sum -c SHA256SUMS` here to verify both copies. Preserve this snapshot when developing later revisions.

Open VG-CTRL-001.kicad_pro in KiCad 10 with standard libraries installed. Use the schematic and board editors. Alt+3 opens the board viewer. Sockets stand in for the two removable modules. The module bodies and cable envelopes are unmodeled.

## First fit check
Print Fit.pdf at actual size. Confirm 80 × 60 mm and a 70 × 50 mm mounting pattern with a ruler. Use unpowered spare modules or measured outlines. Check the enclosure bosses, lid, battery and cable bends. Owner reports a successful paper fit. Check the vendor preview and outstanding items below before approving an order.

- J1 and J2 assume two 8-pin sockets on 15.24 mm centers, pitch 2.54 mm. Compare the USB-up pin sequence in the schematic to your C3. Check USB insertion room and antenna clearance. A provisional 11.24 × 10 mm two-layer keepout is centered between the headers at the lower board edge. Verify it against the actual antenna before release.
- J3 assumes the Adafruit INA260 with pin 1 at VCC, screw terminals to the right. Confirm all eight positions and provide mechanical support against battery cable loads. Only logic connects to carrier traces. Retain the external DFRobot and verified battery harness.
- J4 and J5 propose vertical JST PH, 2 mm. Pin order GND, 3V3, SDA, SCL. Verify mating leads and polarity by pin number. J5 is I2C only. Soil sensor selection is open.
- TP1–4 are bare test pads. The square connector pad indicates pin 1.
- ERC and schematic parity checked. All four nets routed. Front and back 0.25 mm I²C, 0.5 mm power, three vias and rear ground fill. Preview.png and Rear.png illustrate white printing on black mask with simulated pad finish. Rerun checks after layout and verify fit before fabrication.

Firmware reference: vaporGrow 4acab0f, GPIO4 SDA and GPIO5 SCL. Compare the installed board against the wired prototype for Wi-Fi, sleep, sign of battery current and five-minute VM uploads.

## J3 fit review

Reference [Adafruit INA260 board](https://github.com/adafruit/Adafruit-INA260-PCB/blob/master/Adafruit%20INA260.brd), JP2. Measured 23 mm square agrees with nominal 22.86 mm. The F.Fab rectangle marks the full bounding box. H5 and H6 are 2.7 mm non-plated support holes for proposed M2.5 nylon hardware. Check support, screw head clearance and wire exit with a physical mockup.
With terminal facing right, components up, the header runs from VCC at top through GND, SCL, SDA, ALERT, VBUS, IN+ and IN−. J3 requires downward male pins. Pins 5–8 have no carrier traces but may be live through the module. Verify polarity and clearance before connecting power.

Coordinates in mm from top left, positive down and right. J3 pin 1 (54, 31), pin 8 (54, 48.78). Body spans x 51.46–74.32, y 28.46–51.32. Module mounting centers (71.78, 31) and (71.78, 48.78). Confirm installed height from carrier surface to terminal top before final tray design.

## VG-002 review
The supplied white logo was traced into native front silkscreen shapes. Rear lettering is mirrored in board coordinates. Board corner radius is 3 mm. White silkscreen and black mask are order choices. Confirm fine logo gaps with the fabricator.
INA260 height measured at 12 mm including board. Assuming a 2.5 mm tray, 5 mm standoffs, 1.6 mm carrier and 11 mm module spacing, the top sits 32.1 mm above the floor before enclosure bosses. Verify actual stack and fastener clearance. Check that the new INA260 matches the reference revision and the pins face down. Keep VG-001 intact.

## HW-466AB fit check
Measured PCB 18 × 23 mm, USB-C overhang about 2 mm. F.Fab shows the board and a T-shaped witness mark at the connector tip. The mark indicates depth only. Assuming centered headers, the body spans x 12.62–30.62 and y 35.39–58.39 mm. The USB tip is near y 33.39 mm. The antenna end sits 1.61 mm inside the carrier. Check the assumed 2.61 mm distance from the last pin centers to the antenna-side edge with a spare module. The copper keepout remains provisional. Check actual cable and antenna clearances before release.

## Prototype quote and acceptance
Only upload VG-CTRL-001-RevA-Gerbers.zip to the bare PCB quote tool. Choose 80 × 60 mm, 2 layers, FR-4, 1.6 mm, 1 oz, black mask and white silkscreen. Select lead-free HASL to match this order. No assembly or stencil. Check both sides, rounded outline, connector holes, six unplated mounting holes and logo in the fabricator preview.
KiCad 10.0.8 ERC, DRC and schematic parity passed. Export checks matched 35 plated holes to pad centers and 16 used connector pin assignments on both layers. These checks cannot detect a wrong physical module variant. Confirm the spare's GPIO5 and GPIO4 positions, actual antenna placement and mating cable polarity. Wi-Fi performance and mechanical support remain prototype tests.
Assemble one first. Check bare-board continuity and isolation with power removed. Fit the C3 USB-up and check rails before adding modules. Remove power before changing connections. Verify both I2C addresses and use a unique vg-002 ID. Keep VG-001 running. Battery telemetry requires the separate monitored harness and a common reference.
