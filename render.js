/* Pure drawing helpers: they turn a snapshot from bridge.py into Plotly
 * traces/layout and into text. No DOM access here, so they can be used
 * independently from the page. In the browser they are plain global functions. */

var DEFAULT_CAMERA = {
    eye: { x: 1.55, y: 1.65, z: 1.15 },
    center: { x: 0, y: 0, z: 0 },
    up: { x: 0, y: 0, z: 1 },
  };
  
  var COLORS = {
    background: '#f7f5ef',
    grid: '#dedbd2',
    text: '#65645e',
    star: '#69735f',
    selected: '#b05d3b',
    edge: '#a5aa9a',
    highlight: '#d34f3c',
    clusters: ['#d95f02', '#1b9e77', '#7570b3', '#e7298a',
      '#66a61e', '#e6ab02', '#a6761d', '#666666'],
  };
  
  /* Number -> text; null (e.g. "shortest edge" with fewer than 2 stars) -> a dash. */
  function formatNumber(value, digits) {
    if (value === null || value === undefined || !Number.isFinite(value)) return '—';
    return value.toFixed(digits === undefined ? 3 : digits);
  }
  
  /* Plotly shows hover text as mini-HTML, so star names (typed by the user,
   * later also read from CSV files) must not be able to inject tags. */
  function escapeHoverText(text) {
    return String(text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }
  
  function formatCoords(star) {
    return '(' + formatNumber(star.x, 2) + ', ' + formatNumber(star.y, 2) + ', ' +
      formatNumber(star.z, 2) + ')';
  }
  
  function hoverText(star) {
    return escapeHoverText(star.name) + '<br>x: ' + formatNumber(star.x) +
      '<br>y: ' + formatNumber(star.y) + '<br>z: ' + formatNumber(star.z) +
      (star.cluster === undefined ? '' : '<br>Cluster: ' + (star.cluster + 1));
  }
  
  /* The tree is one line trace: every edge contributes (start, end, null);
   * the null makes Plotly lift the pen, so separate edges are not joined. */
  function buildTraces(snap, opts) {
    var showMst = !opts || opts.showMst !== false;
    var selected = opts && opts.selected;
    var edges = opts && opts.edges ? opts.edges : snap.edges;
    var highlight = opts && opts.highlight;
    var showClusters = highlight && highlight.type === 'clusters';
    var starCount = snap.stars.length;
    var markerSize = starCount > 500 ? 2 : starCount > 150 ? 3 : 4;
    var edgeWidth = starCount > 500 ? 1 : starCount > 150 ? 1.25 : 2;
    var ex = [], ey = [], ez = [];
    if (showMst) {
      for (var e = 0; e < edges.length; e++) {
        var a = snap.stars[edges[e][0]];
        var b = snap.stars[edges[e][1]];
        ex.push(a.x, b.x, null);
        ey.push(a.y, b.y, null);
        ez.push(a.z, b.z, null);
      }
    }
    var edgeTrace = {
      type: 'scatter3d', mode: 'lines', name: 'Tree',
      x: ex, y: ey, z: ez,
      line: { color: COLORS.edge, width: edgeWidth },
      opacity: starCount > 150 ? 0.42 : 0.7, hoverinfo: 'skip', showlegend: false,
    };
    var traces = [edgeTrace];
    if (highlight && highlight.type === 'edge' && highlight.edge) {
      var highlighted = highlight.edge;
      var a = snap.stars[highlighted[0]];
      var b = snap.stars[highlighted[1]];
      traces.push({
        type: 'scatter3d', mode: 'lines+markers', name: 'Highlighted edge',
        x: [a.x, b.x], y: [a.y, b.y], z: [a.z, b.z],
        text: [
          escapeHoverText(a.name) + ' — ' + escapeHoverText(b.name) +
            '<br>Length: ' + formatNumber(highlighted[2]),
          escapeHoverText(b.name) + ' — ' + escapeHoverText(a.name) +
            '<br>Length: ' + formatNumber(highlighted[2]),
        ],
        hovertemplate: '%{text}<extra></extra>',
        line: { color: COLORS.highlight, width: Math.max(4, edgeWidth * 2.5) },
        marker: { color: COLORS.highlight, size: Math.max(7, markerSize * 2) },
        showlegend: false,
      });
    }
    var sizes = [];
    var colors = [];
    for (var i = 0; i < snap.stars.length; i++) {
      var on = selected != null && snap.stars[i].name === selected;
      var cluster = Number.isInteger(snap.stars[i].cluster) ? snap.stars[i].cluster : 0;
      sizes.push(on ? Math.max(8, markerSize * 2) :
        showClusters ? Math.max(5, markerSize) : markerSize);
      colors.push(on ? COLORS.selected : showClusters
        ? COLORS.clusters[cluster % COLORS.clusters.length]
        : COLORS.star);
    }
    var starTrace = {
      type: 'scatter3d', mode: 'markers', name: 'Stars',
      x: snap.stars.map(function (s) { return s.x; }),
      y: snap.stars.map(function (s) { return s.y; }),
      z: snap.stars.map(function (s) { return s.z; }),
      text: snap.stars.map(hoverText),
      hovertemplate: '%{text}<extra></extra>',
      marker: { size: sizes, color: colors },
      showlegend: false,
    };
    traces.push(starTrace);
    return traces;
  }
  
  /* The camera is deliberately NOT set here: 'uirevision' makes Plotly keep
   * whatever rotation/zoom the user has, so adding a star doesn't reset the view. */
  function buildLayout(snap, opts) {
    opts = opts || {};
    var empty = snap.stars.length === 0;
    function axis(title, showPlanes) {
      var ax = {
        title: { text: title },
        color: COLORS.text,
        tickfont: { size: 10, color: COLORS.text },
        tickformat: '~g',
        nticks: 6,
        ticks: 'outside',
        showgrid: showPlanes,
        gridcolor: COLORS.grid,
        zerolinecolor: COLORS.grid,
        zeroline: showPlanes,
        showline: true,
        showbackground: showPlanes,
        backgroundcolor: COLORS.background,
      };
      if (empty) { ax.range = [-1, 1]; ax.autorange = false; } else { ax.autorange = true; }
      return ax;
    }
    return {
      paper_bgcolor: COLORS.background,
      margin: { l: 0, r: 0, t: 0, b: 0 },
      showlegend: false,
      uirevision: 'keep',
      hoverlabel: { bgcolor: '#fffefa', font: { color: '#34342f' } },
      scene: {
        aspectmode: 'data',           // true distances, so the tree looks right
        dragmode: 'turntable',
        camera: {
          eye: DEFAULT_CAMERA.eye,
          center: DEFAULT_CAMERA.center,
          up: DEFAULT_CAMERA.up,
          projection: { type: 'orthographic' },
        },
        bgcolor: COLORS.background,
        xaxis: axis('X coordinate', opts.showPlanes !== false),
        yaxis: axis('Y coordinate', opts.showPlanes !== false),
        zaxis: axis('Z coordinate', opts.showPlanes !== false),
      },
    };
  }
  
  /* [label, text, action] rows for the bottom statistics panel. */
  function statsRows(stats, shortestLength, longestLength) {
    return [
      ['Stars', String(stats.stars), null],
      ['Tree edges', String(stats.edges), null],
      ['Total length', formatNumber(stats.total_length), null],
      ['Shortest edge', formatNumber(shortestLength),
        shortestLength === null ? null : 'shortest'],
      ['Longest edge', formatNumber(longestLength),
        longestLength === null ? null : 'longest'],
      ['Average edge', formatNumber(stats.average), null],
      ['Clusters', String(stats.clusters), stats.stars ? 'clusters' : null],
    ];
  }
  
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      DEFAULT_CAMERA, COLORS, formatNumber, escapeHoverText, formatCoords,
      hoverText, buildTraces, buildLayout, statsRows,
    };
  }