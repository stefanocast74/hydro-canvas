# Case 6 — Pump Trip with Air Vessel Protection

This case study shows a pump trip on a pumping system protected by an
air vessel. It is a demonstration of the Pump (four-quadrant Suter
curves, free run-down under inertia) and AirTank nodes working
together. No independent reference solution is shown for this case.

## Layout

A suction reservoir feeds a pump, which discharges through an air
vessel into a delivery reservoir at higher elevation. The transient
is a pump trip: the motor is lost, and the pump decelerates under
hydraulic reaction alone, with no check valve downstream to prevent
reverse flow.

![Layout of the pumping system: suction reservoir, pump, air vessel, and delivery reservoir, connected by pipes P1, P2 and P3](case_6_layout.png)

Key parameters:

| Element | Parameter | Value |
|---|---|---|
| Suction reservoir | Level | 3 m.asl |
| Delivery reservoir | Level | 61 m.asl |
| Pipes P1, P2, P3 | Diameter | 0.10226 m |
| Pipe P1 | Length | 6 m |
| Pipe P2 | Length | 12 m |
| Pipe P3 | Length | 288 m |
| Pump | Rated flow | 0.03194 m³/s |
| Pump | Rated head | 115.0 m |
| Pump | Rated speed | 1760 rpm |
| Pump | Best efficiency | 0.90 |
| Pump | Specific speed Ns | 15.7 |
| Pump | Inertia | 1.05 kg·m² |
| Air vessel | Initial gas volume | 0.01416 m³ |
| Air vessel | Tank cross-section | 1.0 m² |
| Air vessel | Orifice cross-section | 0.007854 m² |
| Air vessel | Polytropic exponent | 1.2 |
| Air vessel | Inlet/outlet loss coefficients | 0.0 / 0.0 |

## Modeling notes

The pump is modeled with full four-quadrant characteristic curves,
not a simplified pump-off curve, and without a check valve on its
discharge side — so reverse flow through the pump is possible once
the transient develops, rather than being blocked. On trip, the
pump's speed is not imposed: it is computed from the rotating
masses' equation of motion, decelerating under hydraulic torque alone
once motor power is lost.

## Results

The plots below show the pump flow and the air vessel gas volume
after the trip. Reproducing them follows the usual workflow: mesh,
then stabilization with an accepted steady state, then the transient
run — see *Workflow* and *Plot results*.

![Flow through the pump after trip](case_6_flow.png)

![Air vessel gas volume after trip](case_6_airtank.png)

The pump flow drops sharply right after the trip, shows a short
shoulder around 1 second, crosses zero and reaches its largest
reverse value around 7–8 seconds, then settles at a steady reverse
flow through the stopped pump after about 12–15 seconds. The air
vessel expands while it feeds the delivery line, reaching its
largest gas volume at about 3.5 seconds, and then settles to a new,
larger volume as the system comes to rest.

## References

- Brown, R. J., & Rogers, D. C. (1980). Development of Pump
  Characteristics from Field Tests. *ASME Journal of Mechanical
  Design*, 102(4), 807–817 — pump characteristics (Ns = 15.7).
