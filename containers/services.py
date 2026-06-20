"""Container packing and PackList comparison (spec §4.7, §5.5)."""

from dataclasses import dataclass, field


def pack_asset(asset, container):
    """Place an asset into a container.

    Clears the asset's own location/spot, since a containerised asset inherits
    the container's location (spec §4.3 constraint).
    """
    asset.container = container
    asset.location = None
    asset.spot = None
    asset.save(update_fields=["container", "location", "spot", "updated_at"])
    return asset


def unpack_asset(asset, *, location=None, spot=None):
    """Remove an asset from its container, optionally placing it on a shelf."""
    asset.container = None
    asset.location = location
    asset.spot = spot
    asset.save(update_fields=["container", "location", "spot", "updated_at"])
    return asset


@dataclass
class PackLineStatus:
    """One expected PackList line compared against current contents."""

    label: str
    expected: int
    present: int

    @property
    def missing(self):
        return max(0, self.expected - self.present)

    @property
    def ok(self):
        return self.missing == 0


@dataclass
class PackListComparison:
    """Result of comparing a container's contents to its expected PackList."""

    lines: list = field(default_factory=list)
    extras: list = field(default_factory=list)  # present but not expected

    @property
    def missing_count(self):
        return sum(line.missing for line in self.lines)

    @property
    def is_complete(self):
        return self.missing_count == 0


def compare_packlist(container):
    """Compare current contents against the expected PackList (spec §4.7).

    Type lines expect ``quantity`` units of a type; specific-unit lines expect
    that exact asset. Missing = expected minus present per line. Extras are
    assets currently in the container that no expected line accounts for.
    """
    current = list(container.assets.select_related("asset_type").all())
    expected_type_ids = set()
    expected_asset_ids = set()
    lines = []

    for item in container.packlist_items.select_related("asset_type", "asset"):
        if item.asset_id:
            present = 1 if any(a.id == item.asset_id for a in current) else 0
            lines.append(PackLineStatus(item.asset.asset_tag, expected=1, present=present))
            expected_asset_ids.add(item.asset_id)
        else:
            present = sum(1 for a in current if a.asset_type_id == item.asset_type_id)
            lines.append(
                PackLineStatus(item.asset_type.name, expected=item.quantity, present=present)
            )
            expected_type_ids.add(item.asset_type_id)

    extras = [
        a
        for a in current
        if a.id not in expected_asset_ids and a.asset_type_id not in expected_type_ids
    ]
    return PackListComparison(lines=lines, extras=extras)
