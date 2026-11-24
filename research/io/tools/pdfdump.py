"""Extract PDF text to .txt files (avoids cp1252 stdout issues)."""
import sys, os, pymupdf

def dump(pdf_path, out_dir=None, max_pages=None):
    out_dir = out_dir or os.path.dirname(pdf_path)
    d = pymupdf.open(pdf_path)
    base = os.path.splitext(os.path.basename(pdf_path))[0]
    out = os.path.join(out_dir, base + ".txt")
    n = d.page_count if not max_pages else min(max_pages, d.page_count)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"# {os.path.basename(pdf_path)}\n# pages={d.page_count}\n\n")
        for i in range(n):
            fh.write(f"\n===== PAGE {i+1} =====\n")
            fh.write(d[i].get_text())
    d.close()
    return out, n

if __name__ == "__main__":
    p = sys.argv[1]
    mp = int(sys.argv[2]) if len(sys.argv) > 2 else None
    o, n = dump(p, max_pages=mp)
    print("WROTE", o, "pages", n)
