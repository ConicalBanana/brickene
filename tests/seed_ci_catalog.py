"""Create the system brick database used by tests in a clean checkout."""

import argparse
import json
from pathlib import Path

from brickene.model.brick import BrickNode, BrickType
from brickene.repository.brick_repository import BrickStore
from brickene.service.brick_service import serialize_brick_definition
from brickene.service.render_service import render_brick_definition_svg_and_layout

BRICK_FIXTURE = Path(__file__).parent / "fixtures" / "ci_bricks.json"


def main() -> None:
    """Seed a new SQLite file with the molecular bricks and canvas tools."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Path to a new SQLite file.")
    args = parser.parse_args()
    if args.database.exists():
        parser.error(f"Database already exists: {args.database}")

    store = BrickStore(args.database)
    entries = json.loads(BRICK_FIXTURE.read_text(encoding="utf-8"))
    for name, entry in entries.items():
        if "id" not in entry:
            continue

        node = BrickNode.from_smiles(
            entry["smiles"], brick_type=BrickType[entry["brick_type"]]
        )
        definition = {"name": name, "alias": [], **serialize_brick_definition(node)}
        svg_text, layout = render_brick_definition_svg_and_layout(definition)
        store.save_system_brick(
            entry["id"], definition, svg_text=svg_text, layout_payload=layout
        )

    store.save_system_brick(
        "900",
        {
            "name": "Duplicator",
            "alias": [],
            "brick_type": "TOOL",
            "nodes": [
                {
                    "index": index,
                    "kind": "port",
                    "side": "left" if index < 7 else "right",
                }
                for index in range(1, 8)
            ],
            "edges": [],
            "tool_action": "duplicate",
        },
    )
    store.save_system_brick(
        "901",
        {
            "name": "User defined",
            "alias": [],
            "brick_type": "TOOL",
            "nodes": [],
            "edges": [],
            "inline_configuration": True,
        },
    )
    period = BrickNode.from_smiles("[*:1][W:1][*:2]", brick_type=BrickType.TOOL)
    store.save_system_brick(
        "902",
        {
            "name": "period",
            "alias": [],
            **serialize_brick_definition(period),
            "tool_kind": "period",
            "default_period_number": 1,
        },
    )


if __name__ == "__main__":
    main()
