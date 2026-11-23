
# Galaxy Explorer

A 3D model of the stars of a galaxy with a minimum spanning tree, built step by step.
Python (running in the browser through Pyodide) does the work; Plotly draws the 3D view.

## Run it locally

The page loads Python files with `fetch`, so it must be served, not opened by double-click:

    python3 -m http.server 8000

then visit <http://localhost:8000>. An internet connection is needed for the Pyodide and
Plotly libraries (the versions are pinned in `Index.html`).
Save CSV downloads the current galaxy, Load CSV replaces it after confirmation, and
Import CSV adds valid rows while reporting rejected rows.
Sidebar sections collapse from their headings. The star list supports selection,
double-click editing, and hover-to-delete; the plus button opens the add form.
Presentation presets include symmetric three- and four-star tie examples, separated
clusters, and a synthetic Milky Way-inspired spiral (not observed star data).
The view uses Z-up turntable rotation and orthographic projection; the XYZ coordinate
planes can be toggled above the plot. Click the shortest- or longest-edge statistic
to highlight that link, or click Clusters to color-code cluster membership.
The Network designs panel lists clickable equal-cost tree layouts. For up to 32
stars, it enumerates the distinct MSTs (up to 64); larger networks sample up to
four Prim start points. Comparing equally short instrument or relay layouts helps
identify links affected by tie-breaking. The app does not model terrain, access, or
line-of-sight; those remain human review criteria, and no MST layout includes backup
links. Each tree has a stable ID based on the named star coordinates and its edges;
stars are sorted by name before tie-breaking, so the same data produces the same
baseline tree and IDs regardless of load order.

The tree is built with Prim's algorithm in O(n^2) time for this implicit complete
graph. Dijkstra answers a different question: shortest paths from one source, not
the minimum-total-length network connecting all stars. With an adjacency matrix,
Dijkstra is also O(n^2); a binary-heap implementation is O((V + E) log V), which
is O(n^2 log n) for this dense complete graph. An MST has no backup links, so
fault-tolerant deployments would need extra edges beyond the MST.

## Run the tests

    python3 -m unittest -v    # Galaxy, CSV storage and bridge validation

## Files

| File | Role |
|---|---|
| `Galaxy.py` | Stars, names, coordinates, validation, `tree()` |
| `mst.py` | Prim's algorithm (O(n^2)), equal-cost tree variants, and Kruskal for test cross-checks |
| `Analysis.py` | Clustering (cut the longest tree edges) and statistics |
| `storage.py` | CSV parsing/export shared by the browser and Python API; optional JSON file storage |
| `bridge.py` | Glue between the page and the modules above |
| `render.js` | Turns a snapshot into Plotly traces, layout and text |
| `app.js`, `Index.html`, `style.css` | The page, add/edit/remove form, and star selection |
