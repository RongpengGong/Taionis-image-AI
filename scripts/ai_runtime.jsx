// Taionis (太元) image-AI — Illustrator runtime. Executed by ai_session.py through `do javascript`.
// Expects a global TAIONIS_CALL = {op: "...", ...} defined before this file's body.
// Returns "OK|<json>" or "ERROR|<message>". Never saves unless op == "save".
(function () {
  var C = TAIONIS_CALL;
  var previousLevel = app.userInteractionLevel;

  function q(s) {
    s = String(s);
    var out = '"';
    for (var i = 0; i < s.length; i++) {
      var ch = s.charAt(i), code = s.charCodeAt(i);
      if (ch === '"' || ch === '\\') out += '\\' + ch;
      else if (code < 32 || code > 126) { var h = code.toString(16); while (h.length < 4) h = '0' + h; out += '\\u' + h; }
      else out += ch;
    }
    return out + '"';
  }
  function stringify(v) {
    if (v === null || v === undefined) return 'null';
    if (typeof v === 'number') return isFinite(v) ? String(v) : 'null';
    if (typeof v === 'boolean') return v ? 'true' : 'false';
    if (typeof v === 'string') return q(v);
    if (v instanceof Array) { var a = []; for (var i = 0; i < v.length; i++) a.push(stringify(v[i])); return '[' + a.join(',') + ']'; }
    var parts = [];
    for (var k in v) if (v.hasOwnProperty(k)) parts.push(q(k) + ':' + stringify(v[k]));
    return '{' + parts.join(',') + '}';
  }

  function findDoc(name) {
    for (var i = 0; i < app.documents.length; i++) if (app.documents[i].name === name) return app.documents[i];
    throw new Error('TARGET_DOCUMENT_MISSING: "' + name + '" is no longer open; nothing was drawn');
  }

  function rgb(c) { var r = new RGBColor(); r.red = c[0]; r.green = c[1]; r.blue = c[2]; return r; }

  // ------------------------------------------------------------------ coordinates
  var L = 0, T = 0;
  function P(p) { return [L + p[0], T - p[1]]; }

  // ------------------------------------------------------------------ containers
  function childByName(collection, name) {
    for (var i = 0; i < collection.length; i++) if (collection[i].name === name) return collection[i];
    return null;
  }
  function layerFor(doc, name) {
    var lname = name || C.rootLayer;
    var layer = childByName(doc.layers, lname);
    if (!layer) {
      layer = doc.layers.add();
      layer.name = lname;
      // keep user-visible order: layers created later sit above earlier ones
    }
    if (layer.locked) throw new Error('LAYER_LOCKED: ' + lname);
    return layer;
  }
  // Every new child is registered in SVG paint order, including a group's
  // first appearance. A pen may finish a foreground object before its background.
  function destinations(doc, atoms, existing, skipped, created) {
    var layers = {}, result = [];
    function scope(parent) { return {parent:parent, children:{}, stack:[]}; }
    for (var i = 0; i < atoms.length; i++) {
      var atom = atoms[i], old = existing['#' + atom.id];
      if (old && !C.recover) { result.push({parent:old.parent, old:old}); continue; }
      var key = '#' + (atom.layer || C.rootLayer);
      var dest = layers[key];
      if (!dest) dest = layers[key] = scope(layerFor(doc, atom.layer));
      var groups = atom.groups || [];
      for (var j = 0; j < groups.length; j++) {
        var name = groups[j], gkey = '#' + name;
        if (!dest.children[gkey]) {
          var g = childByName(dest.parent.groupItems, name);
          if (!g) {
            g = dest.parent.groupItems.add();
            g.name = name;
            created.push(g);
            dest.stack.push({item:g});
          } else if (C.recover) {
            // Recover the original slots around already completed groups.
            dest.stack.push({item:g});
          }
          dest.children[gkey] = scope(g);
        }
        dest = dest.children[gkey];
      }
      if (!old && childByName(dest.parent.pageItems, atom.id)) {
        skipped.push(atom.id);
        result.push(null);
        continue;
      }
      var slot = {parent:dest.parent, stack:dest.stack, index:dest.stack.length};
      if (old) { slot.old = old; slot.item = old; slot.parent = old.parent; }
      dest.stack.push(slot);
      result.push(slot);
    }
    return result;
  }

  function putObject(doc, atom, slot) {
    var item;
    if (atom.kind === 'path') item = drawPath(doc, slot.parent, atom);
    else if (atom.kind === 'text') item = drawText(doc, slot.parent, atom);
    else if (atom.kind === 'image') item = drawImage(doc, slot.parent, atom);
    else throw new Error('Unknown atom kind ' + atom.kind);
    try {
      item.name = atom.id;
      if (atom.opacity !== undefined && atom.opacity < 100) item.opacity = atom.opacity;
      if (slot.old) {
        item.move(slot.old, ElementPlacement.PLACEBEFORE);
        slot.old.remove();
      } else {
        for (var i = slot.index + 1; i < slot.stack.length; i++) {
          if (!slot.stack[i].item) continue;
          item.move(slot.stack[i].item, ElementPlacement.PLACEAFTER);
          break;
        }
      }
      slot.item = item;
    } catch (problem) {
      try { item.remove(); } catch (ignore) {}
      throw problem;
    }
  }

  // ------------------------------------------------------------------ paint
  function makePaint(doc, paint, item) {
    if (paint.type === 'rgb') return rgb(paint.rgb);
    var g = doc.gradients.add();
    g.type = paint.kind === 'radial' ? GradientType.RADIAL : GradientType.LINEAR;
    var stops = paint.stops;
    while (g.gradientStops.length < stops.length) g.gradientStops.add();
    for (var i = 0; i < stops.length; i++) {
      var s = g.gradientStops[i];
      s.rampPoint = Math.max(0, Math.min(100, stops[i][0]));
      s.midPoint = 50;
      s.color = rgb(stops[i][1]);
      try { s.opacity = stops[i][2]; } catch (e) {}
    }
    var gc = new GradientColor();
    gc.gradient = g;
    gc.origin = P(paint.origin);
    gc.angle = paint.angle;
    gc.length = paint.length;
    return gc;
  }

  function applyStyle(doc, item, atom) {
    if (atom.fill) {
      item.filled = true;
      item.fillColor = makePaint(doc, atom.fill, item);
      // GradientColor.angle is ignored on assignment; rotate only the fill gradient instead.
      // Illustrator then spans the gradient across the object's bounds along that angle.
      if (atom.fill.type === 'gradient' && atom.fill.kind === 'linear' && Math.abs(atom.fill.angle) > 0.01)
        item.rotate(atom.fill.angle, false, false, true, false, Transformation.CENTER);
    } else item.filled = false;
    if (atom.stroke) {
      item.stroked = true;
      item.strokeColor = makePaint(doc, atom.stroke, item);
      item.strokeWidth = atom.strokeWidth;
      item.strokeCap = atom.cap === 'round' ? StrokeCap.ROUNDENDCAP : (atom.cap === 'square' ? StrokeCap.PROJECTINGENDCAP : StrokeCap.BUTTENDCAP);
      item.strokeJoin = atom.join === 'round' ? StrokeJoin.ROUNDENDJOIN : (atom.join === 'bevel' ? StrokeJoin.BEVELENDJOIN : StrokeJoin.MITERENDJOIN);
      item.strokeMiterLimit = Math.max(1, atom.miter || 4);
      item.strokeDashes = atom.dash || [];
    } else item.stroked = false;
  }

  function buildPath(pathItem, sp) {
    var pts = sp.points;
    var anchors = [];
    for (var i = 0; i < pts.length; i++) anchors.push(P(pts[i][0]));
    pathItem.setEntirePath(anchors);
    for (var j = 0; j < pts.length; j++) {
      var pp = pathItem.pathPoints[j];
      pp.leftDirection = P(pts[j][1]);
      pp.rightDirection = P(pts[j][2]);
      var smooth = Math.abs((pts[j][1][0] - pts[j][0][0]) * (pts[j][2][1] - pts[j][0][1]) - (pts[j][1][1] - pts[j][0][1]) * (pts[j][2][0] - pts[j][0][0])) < 1e-3
        && !(pts[j][1][0] === pts[j][0][0] && pts[j][1][1] === pts[j][0][1]);
      pp.pointType = smooth ? PointType.SMOOTH : PointType.CORNER;
    }
    pathItem.closed = sp.closed;
  }

  function drawPath(doc, container, atom) {
    var item;
    if (atom.subpaths.length === 1) {
      item = container.pathItems.add();
      buildPath(item, atom.subpaths[0]);
      applyStyle(doc, item, atom);
      item.evenodd = !!atom.evenodd;
    } else {
      item = container.compoundPathItems.add();
      for (var i = 0; i < atom.subpaths.length; i++) {
        var p = item.pathItems.add();
        buildPath(p, atom.subpaths[i]);
      }
      // style lives on the member paths of a compound path
      for (var k = 0; k < item.pathItems.length; k++) {
        applyStyle(doc, item.pathItems[k], atom);
        item.pathItems[k].evenodd = !!atom.evenodd;
      }
    }
    return item;
  }

  // ------------------------------------------------------------------ fonts
  if (!$.global.__taionisFonts) $.global.__taionisFonts = {};
  var ALIASES = { 'sans-serif': 'Arial', 'serif': 'Times New Roman', 'monospace': 'Courier New',
    '苹方': 'PingFang SC', '思源黑体': 'Source Han Sans SC', '思源宋体': 'Source Han Serif SC',
    '黑体': 'Heiti SC', '宋体': 'Songti SC', '楷体': 'Kaiti SC', '微软雅黑': 'Microsoft YaHei' };
  var PS_GUESS = {
    // Illustrator may return the localised family name (苹方-简) on macOS.
    'PingFang SC': ['PingFangSC-Regular', 'PingFangSC-Semibold', 'PingFangSC-Regular', 'PingFangSC-Semibold'],
    'Arial': ['ArialMT', 'Arial-BoldMT', 'Arial-ItalicMT', 'Arial-BoldItalicMT'],
    'Times New Roman': ['TimesNewRomanPSMT', 'TimesNewRomanPS-BoldMT', 'TimesNewRomanPS-ItalicMT', 'TimesNewRomanPS-BoldItalicMT'],
    'Helvetica': ['Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique', 'Helvetica-BoldOblique'],
    'Courier New': ['CourierNewPSMT', 'CourierNewPS-BoldMT', 'CourierNewPS-ItalicMT', 'CourierNewPS-BoldItalicMT']
  };
  function font(family, bold, italic) {
    family = ALIASES[family] || family;
    var key = family + '|' + bold + '|' + italic;
    var cache = $.global.__taionisFonts;
    if (cache[key]) { try { return app.textFonts.getByName(cache[key]); } catch (e) {} }
    var idx = (bold ? 1 : 0) + (italic ? 2 : 0);
    var guess = PS_GUESS[family];
    if (guess) { try { var f0 = app.textFonts.getByName(guess[idx]); cache[key] = f0.name; return f0; } catch (e) {} }
    var best = null, fallback = null;
    for (var i = 0; i < app.textFonts.length; i++) {
      var f = app.textFonts[i];
      if (f.family !== family) continue;
      var st = f.style.toLowerCase();
      var isB = /bold|black|heavy|semibold/.test(st), isI = /italic|oblique/.test(st);
      if (isB === !!bold && isI === !!italic && (!best || st === 'regular' || st === 'bold' || st === 'italic' || st === 'bold italic')) best = f;
      if (!fallback || st === 'regular') fallback = f;
    }
    var chosen = best || fallback;
    if (!chosen) { chosen = app.textFonts.getByName('ArialMT'); missing.push(family); }
    cache[key] = chosen.name;
    return chosen;
  }
  var missing = [];

  function drawText(doc, container, atom) {
    var tf = container.textFrames.pointText(P(atom.anchor));
    var full = '';
    for (var i = 0; i < atom.runs.length; i++) full += atom.runs[i].text;
    tf.contents = full;
    var pos = 0;
    for (var r = 0; r < atom.runs.length; r++) {
      var run = atom.runs[r];
      var f = font(run.family, run.bold, run.italic);
      for (var c = 0; c < run.text.length; c++) {
        var ca = tf.characters[pos + c].characterAttributes;
        ca.textFont = f;
        ca.size = run.size;
        if (run.fill) ca.fillColor = rgb(run.fill);
        if (run.shift) ca.baselineShift = run.shift;
        if (run.tracking) ca.tracking = run.tracking;
      }
      pos += run.text.length;
    }
    var j = atom.align === 'middle' ? Justification.CENTER : (atom.align === 'end' ? Justification.RIGHT : Justification.LEFT);
    tf.textRange.paragraphAttributes.justification = j;
    // re-pin the baseline anchor after justification and rotation
    var target = P(atom.anchor);
    if (atom.rotation) tf.rotate(atom.rotation);
    var a = tf.anchor;
    if (target[0] !== a[0] || target[1] !== a[1])
      tf.translate(target[0] - a[0], target[1] - a[1]);
    return tf;
  }

  function drawImage(doc, container, atom) {
    // embed() replaces the PlacedItem. Isolate the result so naming and
    // stacking apply to the real embedded object instead of a stale reference.
    var holder = container.groupItems.add();
    try {
      var pi = holder.placedItems.add(), b = atom.box;
      pi.file = new File(atom.file);
      pi.width = b[2]; pi.height = b[3];
      pi.position = P([b[0], b[1]]);
      pi.embed();
      if (!holder.pageItems.length) throw new Error('Empty image: ' + atom.id);
      if (holder.pageItems.length > 1) return holder;
      var embedded = holder.pageItems[0];
      embedded.move(holder, ElementPlacement.PLACEBEFORE);
      holder.remove();
      return embedded;
    } catch (e) {
      try { holder.remove(); } catch (ignore) {}
      throw e;
    }
  }

  function indexByName(doc, wanted) {
    var map = {};
    for (var i = 0; i < doc.pageItems.length; i++) {
      var it = doc.pageItems[i];
      if (it.name && wanted['#' + it.name] && !map['#' + it.name]) map['#' + it.name] = it;
    }
    return map;
  }

  function counts(doc) {
    return { pathItems: doc.pathItems.length, compoundPathItems: doc.compoundPathItems.length,
      textFrames: doc.textFrames.length, placedItems: doc.placedItems.length, rasterItems: doc.rasterItems.length,
      pageItems: doc.pageItems.length, layers: doc.layers.length };
  }

  try {
    app.userInteractionLevel = UserInteractionLevel.DONTDISPLAYALERTS;
    var result = {};
    if (C.op === 'ping') {
      result = { version: app.version, documents: app.documents.length };
    } else if (C.op === 'new') {
      var space = C.colorMode === 'cmyk' ? DocumentColorSpace.CMYK : DocumentColorSpace.RGB;
      var doc = app.documents.add(space, C.width, C.height);
      doc.layers[0].name = C.rootLayer;
      app.redraw();
      result = { document: doc.name, artboard: doc.artboards[0].artboardRect };
    } else if (C.op === 'draw') {
      var doc = findDoc(C.document);
      app.activeDocument = doc;
      var ab = doc.artboards[0].artboardRect;
      L = ab[0]; T = ab[1];
      var drawn = [], skipped = [], replaced = [];
      var existing = {};
      if (C.mode === 'update') {
        var wanted = {};
        for (var w = 0; w < C.atoms.length; w++) wanted['#' + C.atoms[w].id] = true;
        existing = indexByName(doc, wanted);
      }
      var created = [];
      var slots = destinations(doc, C.atoms, existing, skipped, created);
      var commit = function (index) {
        var slot = slots[index], atom = C.atoms[index];
        if (!slot) return;
        putObject(doc, atom, slot);
        if (slot.old) replaced.push(atom.id);
        drawn.push(atom.id);
      };
      var playback = null, interrupted = null;
      if (C.cursorPlan) {
        try {
          playback = playCursors(doc, C.cursorPlan, C.atoms, {point:P, rgb:rgb, text:drawText, commit:commit, update:C.mode === 'update'});
        } catch (failure) {
          // Remove only empty groups from this attempt, deepest first.
          for (var k = created.length - 1; k >= 0; k--) {
            try { if (!created[k].pageItems.length) created[k].remove(); } catch (ignore) {}
          }
          // A stopped timeline can have non-consecutive IDs. Report exact progress.
          interrupted = failure.message + ' (runtime line ' + failure.line + ')';
        }
      } else {
        for (var i = 0; i < C.atoms.length; i++) {
          commit(i);
          if (C.redrawEvery && (drawn.length % C.redrawEvery === 0)) { app.redraw(); if (C.delayMs) $.sleep(C.delayMs); }
        }
      }
      app.redraw();
      result = { drawn: drawn.length, replaced: replaced, skipped: skipped, missingFonts: missing, counts: counts(doc) };
      if (playback) result.playback = playback;
      if (interrupted) { result.interrupted = interrupted; result.drawnIds = drawn; }
    } else if (C.op === 'remove') {
      var doc = findDoc(C.document);
      var want = {};
      for (var r0 = 0; r0 < C.ids.length; r0++) want['#' + C.ids[r0]] = true;
      var found = indexByName(doc, want), removed = [], notFound = [];
      for (var r1 = 0; r1 < C.ids.length; r1++) {
        var victim = found['#' + C.ids[r1]];
        if (victim) { victim.remove(); removed.push(C.ids[r1]); } else notFound.push(C.ids[r1]);
      }
      app.redraw();
      result = { removed: removed, notFound: notFound, counts: counts(doc) };
    } else if (C.op === 'doctor') {
      var docs = [];
      for (var d0 = 0; d0 < app.documents.length; d0++) docs.push(app.documents[d0].name);
      var fontsOk = {};
      for (var f0 = 0; f0 < C.fonts.length; f0++) {
        var fam = ALIASES[C.fonts[f0]] || C.fonts[f0], hit = false;
        var g0 = PS_GUESS[fam];
        if (g0) { try { app.textFonts.getByName(g0[0]); hit = true; } catch (e) {} }
        if (!hit) for (var f1 = 0; f1 < app.textFonts.length; f1++) if (app.textFonts[f1].family === fam) { hit = true; break; }
        fontsOk[C.fonts[f0]] = hit;
      }
      result = { version: app.version, documents: docs, fonts: fontsOk };
    } else if (C.op === 'inspect') {
      var doc = findDoc(C.document);
      result = { counts: counts(doc), saved: doc.saved, fullName: (doc.path && String(doc.path)) ? String(doc.fullName) : null };
    } else if (C.op === 'export') {
      var doc = findDoc(C.document);
      var opt = new ExportOptionsPNG24();
      opt.artBoardClipping = true;
      opt.antiAliasing = true;
      opt.transparency = false;
      opt.horizontalScale = opt.verticalScale = C.scalePercent || 200;
      doc.exportFile(new File(C.png), ExportType.PNG24, opt);
      result = { png: C.png };
    } else if (C.op === 'save') {
      var doc = findDoc(C.document);
      var so = new IllustratorSaveOptions();
      so.pdfCompatible = true;
      doc.saveAs(new File(C.ai), so);
      result = { ai: String(doc.fullName), document: doc.name };
    } else throw new Error('Unknown op ' + C.op);
    app.userInteractionLevel = previousLevel;
    return 'OK|' + stringify(result);
  } catch (e) {
    app.userInteractionLevel = previousLevel;
    try { app.redraw(); } catch (e2) {}
    return 'ERROR|' + e.message + (e.line ? ' (runtime line ' + e.line + ')' : '');
  }
})();
