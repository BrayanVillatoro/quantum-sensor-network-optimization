"""Core data model for a single-period power grid instance.

Scope of this first increment: a single time period (one dispatch snapshot).
The decisions are which generators to commit (on/off) and how much each
produces, to meet total demand at lowest cost. Power flow across the network
is not yet enforced — balance is treated as a single "copper plate" node
(total generation == total demand). Lines are recorded here so the later
DC-OPF step can enforce flow limits without changing the data model.

Multi-period dynamics (ramp rates, minimum up/down times) are deliberately
left out until the time dimension is added; they have no meaning in a single
snapshot.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Generator:
    """A dispatchable generating unit.

    Attributes:
        id: Unique identifier.
        bus: Node the generator is attached to.
        p_min: Minimum output in MW when the unit is committed (on).
        p_max: Maximum output in MW.
        cost_per_mwh: Marginal fuel cost in $/MWh.
        startup_cost: Fixed cost incurred for committing the unit this period
            ($). In a single snapshot this acts as a no-load/commitment cost.
    """

    id: str
    bus: str
    p_min: float
    p_max: float
    cost_per_mwh: float
    startup_cost: float = 0.0


@dataclass(frozen=True)
class Line:
    """A transmission line between two buses.

    Capacity and reactance are stored for the future DC power-flow step; they
    are not enforced by the single-period copper-plate model.
    """

    from_bus: str
    to_bus: str
    capacity_mw: float
    reactance: float = 1.0


@dataclass
class GridModel:
    """A complete single-period problem instance.

    Args:
        generators: The dispatchable units.
        lines: Transmission lines (recorded, not yet enforced).
        demand: Mapping of bus -> demand in MW.
    """

    generators: list[Generator] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    demand: dict[str, float] = field(default_factory=dict)

    @property
    def total_demand(self) -> float:
        """Total demand in MW across all buses."""
        return sum(self.demand.values())

    @property
    def buses(self) -> list[str]:
        """All buses referenced by generators, lines, or demand, sorted."""
        names: set[str] = set(self.demand)
        names.update(g.bus for g in self.generators)
        for line in self.lines:
            names.add(line.from_bus)
            names.add(line.to_bus)
        return sorted(names)

    @property
    def total_max_capacity(self) -> float:
        """Sum of every generator's maximum output in MW."""
        return sum(g.p_max for g in self.generators)

    def validate(self) -> None:
        """Check the instance for obvious infeasibility and bad data.

        Raises:
            ValueError: If the instance is malformed or trivially infeasible.
        """
        if not self.generators:
            raise ValueError("Grid has no generators.")

        seen_ids: set[str] = set()
        for g in self.generators:
            if g.id in seen_ids:
                raise ValueError(f"Duplicate generator id: {g.id!r}")
            seen_ids.add(g.id)

            if g.p_min < 0:
                raise ValueError(f"Generator {g.id!r} has negative p_min ({g.p_min}).")
            if g.p_max < g.p_min:
                raise ValueError(
                    f"Generator {g.id!r} has p_max ({g.p_max}) below p_min ({g.p_min})."
                )
            if g.cost_per_mwh < 0:
                raise ValueError(f"Generator {g.id!r} has negative cost_per_mwh.")
            if g.startup_cost < 0:
                raise ValueError(f"Generator {g.id!r} has negative startup_cost.")

        for bus, d in self.demand.items():
            if d < 0:
                raise ValueError(f"Bus {bus!r} has negative demand ({d}).")

        for line in self.lines:
            if line.from_bus == line.to_bus:
                raise ValueError(
                    f"Line connects bus {line.from_bus!r} to itself."
                )
            if line.capacity_mw <= 0:
                raise ValueError(
                    f"Line {line.from_bus!r}->{line.to_bus!r} has non-positive capacity."
                )
            if line.reactance == 0:
                raise ValueError(
                    f"Line {line.from_bus!r}->{line.to_bus!r} has zero reactance."
                )

        # The key feasibility gate: even with everything on, can we meet demand?
        if self.total_max_capacity < self.total_demand:
            raise ValueError(
                f"Infeasible: total max capacity ({self.total_max_capacity} MW) "
                f"is below total demand ({self.total_demand} MW)."
            )
