import sys
from pathlib import Path


from rmscene import read_tree
from rmc.exporters.svg import tree_to_svg


def convert_page(rm_path: Path) -> Path:
    svg_path = rm_path.with_suffix(".svg")
    with open(rm_path, "rb") as f:
        tree = read_tree(f)
    with open(svg_path, "w") as out:
        tree_to_svg(tree, out)
    return svg_path

if __name__ == "__main__":  # only runs when called directly, not when imported
    print(convert_page(Path(sys.argv[1])))
