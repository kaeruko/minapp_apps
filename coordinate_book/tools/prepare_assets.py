"""Extract nine garments from a transparent tops sheet; preview before accepting alignment."""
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
    # Detect garments across the entire sheet, independently of grid boundaries.
    alpha = np.array(sheet)[:,:,3]
    labels, count = label(alpha >= 128)
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    minimum = max(1, int(sheet.width * sheet.height * 0.005))
    ids = np.flatnonzero(sizes >= minimum)
    if len(ids) != 9:
        raise ValueError(f"Expected 9 garments, detected {len(ids)}; minimum area={minimum}; largest components={sorted(sizes[1:], reverse=True)[:15]}")
    regions = []
    from scipy.ndimage import find_objects
    slices = find_objects(labels)
    for k in ids:
        ys,xs = slices[k-1]
        if xs.start == 0 or ys.start == 0 or xs.stop == sheet.width or ys.stop == sheet.height:
            raise ValueError(f"Garment {k} touches sheet boundary")
        regions.append(((ys.start+ys.stop)/2,(xs.start+xs.stop)/2,k,ys,xs))
    regions.sort(key=lambda r:r[0])
    rows = [sorted(regions[i:i+3],key=lambda r:r[1]) for i in range(0,9,3)]
    for row in rows:
        if max(r[0] for r in row)-min(r[0] for r in row) > sheet.height/6:
            raise ValueError("Ambiguous row ordering")
    results = []
    for n,(_,_,k,ys,xs) in enumerate([r for row in rows for r in row],2):
        name = f"top_{n:03}.png"
        a = np.array(sheet.crop((xs.start,ys.start,xs.stop,ys.stop)))
        mask = binary_fill_holes(labels[ys,xs] == k)
        a[:,:,3] = np.where(mask,a[:,:,3],0)
        garment = Image.fromarray(a)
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
