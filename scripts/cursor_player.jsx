// Temporary display for the artboard in a single Illustrator call (ExtendScript ES3).
// Source objects are created by the normal renderer on pen-up, never flattened.
function playCursors(doc, plan, atoms, api) {
  var u = plan.unit, P = api.point, rgb = api.rgb;
  var previousLayer = doc.activeLayer, previousSelection = doc.selection;
  var overlay, ink, markers, pens = [];
  var white = rgb([255, 255, 255]), shadow = rgb([14, 30, 65]);
  var frames = 0, peak = 0, skippedTyping = [];
  var cancel = new File(plan.cancel);
  var opts, clock = function () { return new Date().getTime(); };

  var area = [0, 0, plan.width, plan.height];
  function enterFromPasteboard() {
    // When the view has room, fly in from the grey margins. Artboard exports
    // and close-ups must keep the original, in-frame starting positions.
    if (plan.record || api.update) return;
    var origin = P([0, 0]), v = doc.activeView.bounds;
    var bounds = [v[0] - origin[0], origin[1] - v[1], v[2] - origin[0], origin[1] - v[3]];
    var dims = [plan.width, plan.height];
    var space = [Math.min(-bounds[0], bounds[2] - dims[0]), Math.min(-bounds[1], bounds[3] - dims[1])];
    var axis = space[0] >= space[1] ? 0 : 1, other = 1 - axis;
    if (space[axis] < 80 * u || space[other] < 0) return;
    area = bounds;
    var sides = [[], []];
    for (var i = 0; i < pens.length; i++) {
      var pen = pens[i];
      sides[pen.origin[axis] < dims[axis] / 2 ? 0 : 1].push(pen);
    }
    for (var side = 0; side < 2; side++) {
      var row = sides[side];
      row.sort(function(a, b) { return a.origin[other] - b.origin[other]; });
      for (var j = 0; j < row.length; j++) {
        var offset = space[axis] * (.36 + .36 * ((j * .618 + side * .43) % 1));
        row[j].origin[axis] = side ? dims[axis] + offset : -offset;
        row[j].origin[other] = dims[other] * (j + .42) / row.length;
        var jobs = row[j].jobs;
        // Let viewers see the coloured names before the first stroke.
        var start = jobs[0].begin, end = jobs[jobs.length - 1].finish;
        var extra = Math.min(2.2, plan.duration * .042, .11 * (end - start));
        for (var k = 0; k < jobs.length; k++) {
          jobs[k].begin += extra * (end - jobs[k].begin) / (end - start);
          jobs[k].finish += extra * (end - jobs[k].finish) / (end - start);
        }
      }
    }
  }

  function marker(pen) {
    var g = markers.groupItems.add();
    var outline = [[0, 0], [6.8, 22.8], [11.4, 12.8], [21.9, 9.5]];
    function pointer(offset, color, alpha) {
      var shape = g.pathItems.add(), points = [];
      for (var j = 0; j < outline.length; j++)
        points.push(P([(outline[j][0] + offset) * u, (outline[j][1] + offset) * u]));
      shape.setEntirePath(points);
      shape.closed = true;
      shape.filled = true;
      shape.fillColor = color;
      shape.stroked = true;
      shape.strokeJoin = StrokeJoin.ROUNDENDJOIN;
      shape.strokeWidth = (offset ? 2.8 : 1.8) * u;
      shape.strokeColor = offset ? color : white;
      shape.opacity = alpha;
    }
    pointer(1.1, shadow, 19);
    pointer(0, pen.color, 100);
    pen.arrow = g;
    if (!plan.labels) return;
    var badge = markers.groupItems.add();
    var width = (pen.name.length === 4 ? 42 : 37) * u;
    var origin = P([0, 0]);
    var rect = badge.pathItems.roundedRectangle(origin[1], origin[0], width, 18 * u, 5 * u, 5 * u);
    rect.filled = true;
    rect.fillColor = pen.color;
    rect.stroked = true;
    rect.strokeWidth = .8 * u;
    rect.strokeColor = white;
    var tag = badge.textFrames.pointText(P([0, 13 * u]));
    tag.contents = pen.name;
    var style = tag.textRange.characterAttributes;
    style.textFont = app.textFonts.getByName('Arial-BoldMT');
    style.size = 12.2 * u;
    style.fillColor = white;
    tag.translate((width - tag.width) * .5, 0);
    pen.badge = badge;
    pen.width = width;
  }

  function placeBadges() {
    // Prioritise all nibs over badges. Keep the last clear corner to avoid flicker.
    var boxes = [], i, j;
    function clear(x, y, w, h) {
      if (x < area[0] + u || y < area[1] + u || x + w > area[2] - u || y + h > area[3] - u) return false;
      // Do not slip behind the contextual toolbar just below the artboard.
      if (y + h > plan.height && x < .82 * plan.width && x + w > .18 * plan.width) return false;
      for (var k = 0; k < boxes.length; k++) {
        var b = boxes[k];
        if (x < b[2] && y < b[3] && x + w > b[0] && y + h > b[1]) return false;
      }
      return true;
    }
    for (i = 0; i < pens.length; i++) {
      var t = pens[i].tip;
      if (t) boxes.push([t[0] - u, t[1] - u, t[0] + 21 * u, t[1] + 20 * u]);
    }
    for (i = 0; i < pens.length; i++) {
      var pen = pens[i];
      if (!pen.tip || !pen.badge) continue;
      var x = pen.tip[0], y = pen.tip[1], w = pen.width, h = 18 * u;
      var offsets = [[14 * u, 21 * u], [-w - 4 * u, 16 * u], [8 * u, -h - 5 * u], [-w - 4 * u, -h - 2 * u]];
      var chosen = -1;
      for (j = -1; j < offsets.length; j++) {
        var corner = j < 0 ? pen.corner : j;
        var a = x + offsets[corner][0], b = y + offsets[corner][1];
        if (!clear(a, b, w, h)) continue;
        chosen = corner;
        boxes.push([a - u, b - u, a + w + u, b + h + u]);
        pen.badge.position = P([a, b]);
        break;
      }
      if (chosen >= 0) pen.corner = chosen;
      if (pen.visible !== (chosen >= 0)) {
        pen.visible = chosen >= 0;
        pen.badge.hidden = !pen.visible;
      }
    }
  }

  function previewPath(pen, box) {
    var line = pen.preview.pathItems.add();
    line.filled = box;
    if (box) {
      line.fillColor = pen.color;
      line.closed = true;
      line.opacity = 28;
    }
    line.stroked = true;
    line.strokeColor = pen.color;
    line.strokeWidth = (box ? 2.5 : 1.85) * u;
    line.strokeCap = StrokeCap.ROUNDENDCAP;
    line.strokeJoin = StrokeJoin.ROUNDENDJOIN;
    return line;
  }

  function trace(pen, job, fraction) {
    var all = job.curves, last = all[all.length - 1];
    var target = fraction * last[last.length - 1][2];
    // Each subpath gets its own stroke, so holes do not sprout diagonal lines.
    while (true) {
      var path = all[pen.part], stop = path.length - 1;
      if (!pen.line) {
        pen.line = previewPath(pen, false);
        pen.vertex = 1;
        pen.fixed = [P(path[0])];
      }
      while (pen.vertex < stop && path[pen.vertex][2] <= target)
        pen.fixed.push(P(path[pen.vertex++]));
      var a = path[pen.vertex - 1], b = path[pen.vertex];
      var f = Math.max(0, Math.min(1, (target - a[2]) / (b[2] - a[2])));
      var tip = [a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])];
      if (f > 0 || pen.fixed.length > 1)
        pen.line.setEntirePath(f > 0 ? pen.fixed.concat([P(tip)]) : pen.fixed);
      if (target < path[stop][2] || pen.part === all.length - 1) return tip;
      pen.part++;
      pen.line = null;
    }
  }

  function typeText(pen, atom, job, fraction) {
    if (!pen.text) {
      // Measure a left-aligned frame once. Centred and rotated titles keep a
      // stationary first character while the cursor advances along the baseline.
      var flat = {anchor: atom.anchor, runs: atom.runs, align: 'start', rotation: 0};
      var tf = api.text(doc, pen.preview, flat);
      pen.full = tf.contents;
      pen.ends = [];
      for (var p = 0; p < pen.full.length; p++) {
        var code = pen.full.charCodeAt(p);
        if (code >= 0xd800 && code <= 0xdbff && p + 1 < pen.full.length) p++;
        pen.ends.push(p + 1);
      }
      var angle = -atom.rotation * Math.PI / 180;
      var dx = tf.width * Math.cos(angle), dy = tf.width * Math.sin(angle);
      var bias = atom.align === 'middle' ? .5 : (atom.align === 'end' ? 1 : 0);
      job.start = [atom.anchor[0] - bias * dx, atom.anchor[1] - bias * dy];
      job.end = [job.start[0] + dx, job.start[1] + dy];
      if (bias || atom.rotation) {
        // Create the left-aligned frame at its measured baseline. Illustrator
        // can reject a second translate() on a freshly created text preview.
        var measured = tf;
        flat.anchor = job.start;
        flat.rotation = atom.rotation;
        tf = api.text(doc, pen.preview, flat);
        measured.remove();
      }
      var fill = atom.runs[0].fill;
      if (fill && Math.min(fill[0], fill[1], fill[2]) > 220)
        tf.textRange.characterAttributes.fillColor = pen.color;
      pen.text = tf;
      pen.letters = -1;
    }
    var n = Math.min(pen.ends.length, Math.max(1, Math.ceil(pen.ends.length * fraction)));
    if (n !== pen.letters) {
      pen.text.contents = pen.full.substring(0, n ? pen.ends[n - 1] : 0);
      pen.letters = n;
    }
    return interpolate(job.start, job.end, fraction);
  }

  function interpolate(a, b, r) {
    return [a[0] + r * (b[0] - a[0]), a[1] + r * (b[1] - a[1])];
  }

  function advance(pen, time) {
    if (pen.done) return 0;
    var jobs = pen.jobs;
    while (pen.index < jobs.length && time >= jobs[pen.index].finish) {
      var finished = jobs[pen.index++];
      api.commit(finished.i);
      if (pen.preview) pen.preview.remove();
      pen.preview = pen.line = pen.text = null;
      pen.part = 0;
    }
    if (pen.index === jobs.length) {
      pen.arrow.remove();
      if (pen.badge) pen.badge.remove();
      pen.tip = null;
      pen.done = true;
      return 0;
    }
    var job = jobs[pen.index], atom = atoms[job.i];
    if (time < job.begin) {
      var prev = pen.index ? jobs[pen.index - 1] : null;
      var start = prev ? prev.finish : 0, from = prev ? prev.end : pen.origin;
      var s = (time - start) / (job.begin - start);
      var ease = s * s * (3 - 2 * s);
      pen.tip = interpolate(from, job.start, ease);
      var bend = Math.sin(Math.PI * ease) * .09 * pen.side;
      pen.tip[0] -= (job.start[1] - from[1]) * bend;
      pen.tip[1] += (job.start[0] - from[0]) * bend;
    } else {
      var f = (time - job.begin) / (job.finish - job.begin);
      if (!pen.preview && !job.skipTyping) pen.preview = ink.groupItems.add();
      if (atom.kind === 'text') {
        if (!job.skipTyping) {
          try { pen.tip = typeText(pen, atom, job, f); }
          catch (previewError) {
            // A temporary typing failure must not discard the real label.
            // Only the moving tip remains until api.commit draws the final text.
            job.skipTyping = true;
            skippedTyping.push(atom.id);
            pen.preview.remove();
            pen.preview = pen.text = null;
          }
        }
        if (job.skipTyping) pen.tip = interpolate(job.start, job.end, f);
      }
      else if (job.curves.length) pen.tip = trace(pen, job, f);
      else {
        if (!pen.line) pen.line = previewPath(pen, true);
        var a = job.start, b = interpolate(a, job.end, f);
        pen.line.setEntirePath([P(a), P([b[0], a[1]]), P(b), P([a[0], b[1]])]);
        pen.tip = b;
      }
    }
    pen.arrow.position = P(pen.tip);
    return 1;
  }

  try {
    doc.selection = null;
    overlay = doc.layers.add();
    doc.activeLayer = overlay;
    overlay.name = 'Taionis / Cursors (temporary)';
    ink = overlay.groupItems.add();
    markers = overlay.groupItems.add();
    for (var i = 0; i < plan.lanes.length; i++) {
      var l = plan.lanes[i];
      var pen = {name:l.name, color:rgb(l.color), jobs:l.jobs, origin:l.origin,
                 side:i % 2 ? 1 : -1, part:0, index:0, corner:0, visible:true};
      marker(pen);
      pens.push(pen);
    }
    enterFromPasteboard();
    if (plan.record) {
      opts = new ExportOptionsPNG24();
      opts.artBoardClipping = true;
      opts.antiAliasing = true;
      opts.transparency = false;
      opts.horizontalScale = opts.verticalScale = plan.record.percent;
    }
    var started = clock(), frame = 0;
    while (frame < plan.frames) {
      if (cancel.exists) throw new Error('Cursor drawing stopped by request');
      var time = frame * plan.duration / (plan.frames - 1), active = 0;
      for (i = 0; i < pens.length; i++) active += advance(pens[i], time);
      if (plan.labels) placeBadges();
      peak = Math.max(peak, active);
      // Moving label frames can make Illustrator select their parent groups.
      // Deselect before repainting to keep the collective transform box off screen.
      doc.selection = null;
      app.redraw();
      frames++;
      if (plan.record) {
        var path = plan.record.dir + '/frame-' + ('000000' + frame).slice(-6) + '.png';
        doc.exportFile(new File(path), ExportType.PNG24, opts);
        frame++;
      } else {
        // Skip late *display* frames only. advance() still commits every object.
        if (frame === plan.frames - 1) break;
        frame = Math.min(plan.frames - 1, Math.max(frame + 1, Math.floor((clock() - started) * plan.fps / 1000)));
        var remaining = Math.round(started + frame * 1000 / plan.fps - clock());
        if (remaining > 0) $.sleep(remaining);
      }
    }
    var report = {peak:peak, frames:frames, elapsedMs:clock() - started};
    if (skippedTyping.length) report.skippedTyping = skippedTyping;
    return report;
  } finally {
    if (overlay) overlay.remove();
    doc.activeLayer = previousLayer;
    if (previousSelection && previousSelection.length) {
      // Replaced objects are no longer selectable.
      try { doc.selection = previousSelection; } catch (ignore) {}
    }
    app.redraw();
  }
}
