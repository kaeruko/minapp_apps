"""Split a 3x3 transparent tops sheet; preview before accepting alignment."""
from pathlib import Path
import argparse
import numpy as np
from PIL import Image
from scipy.ndimage import label, binary_fill_holes

ROOT = Path(__file__).resolve().parents[1]

def load(path):
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode != "RGBA":
            raise ValueError(f"{path}: expected RGBA PNG, got {im.format}/{im.mode}")
        return im.copy()

def isolate(im, name):
    a = np.array(im)
    labels, count = label(a[:,:,3] >= 128)
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    if not count:
        raise ValueError(f"{name}: no opaque component")
    k = sizes.argmax()
    if sizes[k] < 0.85 * sizes.sum():
        raise ValueError(f"{name}: ambiguous foreground; component sizes {sorted(sizes[1:], reverse=True)[:10]}")
    mask = binary_fill_holes(labels == k)
    a[:,:,3] = np.where(mask, a[:,:,3], 0)
    out = Image.fromarray(a)
    return out.crop(out.getbbox())

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sheet", type=Path, default=ROOT/"tops_sheet_001.png")
    p.add_argument("--output", type=Path, default=ROOT/"prepared_tops")
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    sheet = load(args.sheet)
    base = load(ROOT/"coordinate_model.png")
    ref = load(ROOT/"top_001.png")
    # Existing HTML scales both images to the same width.
    ref = ref.resize((base.width, round(ref.height*base.width/ref.width)), Image.Resampling.LANCZOS)
    x0,y0,x1,y1 = ref.getbbox()
    w,h = sheet.size
    results = []
    for row in range(3):
        for col in range(3):
            n = 2 + row*3 + col
            name = f"top_{n:03}.png"
            cell = sheet.crop((col*w//3,row*h//3,(col+1)*w//3,(row+1)*h//3))
            alpha = np.array(cell)[:,:,3]
            if any(np.any(edge >= 128) for edge in (alpha[0],alpha[-1],alpha[:,0],alpha[:,-1])):
                raise ValueError(f"{name}: foreground touches cell boundary")
            garment = isolate(cell,name)
            scale = (x1-x0)/garment.width
            garment = garment.resize((x1-x0,round(garment.height*scale)),Image.Resampling.LANCZOS)
            if y0+garment.height > base.height:
                raise ValueError(f"{name}: garment exceeds canvas")
            layer = Image.new("RGBA",base.size)
            layer.alpha_composite(garment,(x0,y0))
            preview = Image.alpha_composite(base,layer)
            results.append((name,layer,preview))
    args.output.mkdir(parents=True)
    for name,layer,preview in results:
        layer.save(args.output/name)
        preview.save(args.output/("preview_"+name))
    print(f"Created {len(results)} candidate layers in {args.output}; inspect previews before use.")

if __name__ == "__main__":
    main()
