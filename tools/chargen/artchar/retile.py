"""retile.py <out.jpg> <cols> <cell w>x<h> <glob or files...> [--labels a,b,c] [--title text]: contact sheet from pictures"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io

a = sys.argv[1:]
out, cols, cell = a[0], int(a[1]), tuple(int(q) for q in a[2].split("x"))
files, labels, title = [], None, None
i = 3
while i < len(a):
    if a[i] == "--labels":
        labels = a[i + 1].split(",")
        i += 2
    elif a[i] == "--title":
        title = a[i + 1]
        i += 2
    else:
        g = sorted(glob.glob(a[i])) if any(ch in a[i] for ch in "*?") else [a[i]]
        files += g
        i += 1
io.sheet(files, cols, cell, labels=labels, title=title).save(out, quality=90)
print("sheet", out, len(files), "cells")
