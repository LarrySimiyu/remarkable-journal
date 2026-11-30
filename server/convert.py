import sys
from pathlib import Path


import pymupdf
from rmscene import read_tree
from rmc.exporters.svg import tree_to_svg


# convert page to svg builds it from .rm file 
def convert_page(rm_path: Path) -> Path:
    svg_path = rm_path.with_suffix(".svg")
    with open(rm_path, "rb") as f:
        tree = read_tree(f)
    with open(svg_path, "w") as out:
        tree_to_svg(tree, out)
    return svg_path

# convert the svg to a png next to it
def svg_to_png(svg_path: Path) -> Path:
    png_path = svg_path.with_suffix(".png")
    doc = pymupdf.open(svg_path)
    page = doc[0] # svg treated as single document 
    pix = page.get_pixmap(dpi=150, alpha=False) # alpha creates white background 
    pix.save(png_path)
    return png_path 

if __name__ == "__main__": 
    svg_path = convert_page(Path(sys.argv[1]))
    print(svg_to_png(svg_path))
