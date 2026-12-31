// Draws the screens that check.luau wrote, close to how Roblox shows them.
//   lune run tests/build_screen/check.luau /tmp/film.json
//   node tests/build_screen/draw.js /tmp/film.json <pictures> <out folder> [folder with fonts' node_modules]
// <pictures> holds the background of each screen (farm_pc.png, farm_phone.png) and one
// picture per item (<item id>.png). Without them those places stay empty.
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const [film, pictures, out, fonts] = process.argv.slice(2);
const art = path.join(__dirname, '../../assets/UI');
const data = file => fs.existsSync(file) ? 'data:image/png;base64,' + fs.readFileSync(file).toString('base64') : '';
const screens = JSON.parse(fs.readFileSync(film, 'utf8'), (key, v) => key === 'children' ? Object.values(v) : v); // an empty table arrives as {}
const images = {}, sizes = {};
for (const dir of [art, pictures]) for (const f of fs.readdirSync(dir)) if (f.endsWith('.png')) {
  images[f.slice(0, -4)] = data(path.join(dir, f));
  const head = fs.readFileSync(path.join(dir, f)).subarray(16, 24);
  sizes[f.slice(0, -4)] = [head.readUInt32BE(0), head.readUInt32BE(4)];
}
let faces = '';
if (fonts) for (const [name, file, weight] of [['Merriweather', 'merriweather', 700], ['BuilderSans', 'figtree', 800], ['Montserrat', 'montserrat', 700]])
  faces += `@font-face{font-family:${name};src:url(data:font/woff2;base64,${fs.readFileSync(path.join(fonts, 'node_modules/@fontsource', file, 'files', `${file}-latin-${weight}-normal.woff2`)).toString('base64')})}`;

// Runs in the page: Roblox's layout rules, as far as these screens use them.
function draw({ tree, images, sizes, scale, width, height, top, back, bar, at }) {
  const pen = document.createElement('canvas').getContext('2d');
  const kids = (n, c) => (n.children || []).filter(k => k.class === c);
  const isGui = n => /Frame|Label|Button|TextBox/.test(n.class);
  const rgb = c => `rgb(${c.map(Math.round)})`;
  const plain = n => n.RichText ? n.Text.replace(/<[^>]*>/g, '') : n.Text || '';
  const font = n => `${n.TextSize}px ${n.FontFace.match(/(\w+)\.json/)[1]}`;
  const pad = n => { const p = kids(n, 'UIPadding')[0]; return p ? [p.PaddingTop, p.PaddingRight, p.PaddingBottom, p.PaddingLeft].map(u => u[1]) : [0, 0, 0, 0]; };
  function sizeOf(n, w, h) {
    const most = kids(n, 'UISizeConstraint')[0], [x, y] = freeSize(n, w, h);
    if (!most) return [x, y];
    const [mostX, mostY] = most.MaxSize.map(v => v ?? Infinity); // no limit is written as null
    if (x > mostX && /Y/.test(n.AutomaticSize)) return [mostX, Math.min(tall(n, mostX), mostY)]; // its text wraps
    return [Math.min(x, mostX), Math.min(y, mostY)];
  }
  function freeSize(n, w, h) {
    const s = n.Size; let x = s[0] * w + s[1]; const y = s[2] * h + s[3];
    if (/X/.test(n.AutomaticSize)) {
      const list = kids(n, 'UIListLayout')[0], p = pad(n);
      if (list) x = Math.max(x, p[1] + p[3] + n.children.filter(isGui).reduce((t, k, i) => t + sizeOf(k, 0, y)[0] + (i ? list.Padding[1] : 0), 0));
      else if (!n.Text) x = Math.max(x, p[1] + p[3] + Math.max(0, ...n.children.filter(isGui).map(k => sizeOf(k, 0, y)[0])));
      else { pen.font = font(n); x = Math.max(x, p[1] + p[3] + pen.measureText(plain(n)).width); }
    }
    if (/Y/.test(n.AutomaticSize)) return [x, tall(n, x)];
    return [x, y];
  }
  // How high something is that grows with its text, or with what is in it from top to bottom.
  function tall(n, w) {
    const p = pad(n), list = kids(n, 'UIListLayout')[0];
    if (list) {
      const shown = n.children.filter(k => isGui(k) && k.Visible);
      return p[0] + p[2] + shown.reduce((t, k, i) => t + sizeOf(k, w - p[1] - p[3], 0)[1] + (i ? list.Padding[1] : 0), 0);
    }
    const grid = kids(n, 'UIGridLayout')[0];
    if (grid) {
      const count = n.children.filter(k => isGui(k) && k.Visible).length, cols = Math.max(1, Math.floor((w - p[1] - p[3] + grid.CellPadding[1]) / (grid.CellSize[1] + grid.CellPadding[1])));
      return p[0] + p[2] + Math.ceil(count / cols) * (grid.CellSize[3] + grid.CellPadding[3]) - grid.CellPadding[3];
    }
    // What stands freely in it, and doesn't take its own height from it.
    const free = n.children.filter(k => isGui(k) && k.Visible && !k.Size[2] && !k.Position[2]);
    const under = Math.max(0, ...free.map(k => k.Position[3] + sizeOf(k, w - p[1] - p[3], 0)[1]), ...n.children.filter(k => isGui(k) && /Y/.test(k.AutomaticSize)).map(k => sizeOf(k, w - p[1] - p[3], 0)[1]));
    if (!n.Text) return p[0] + p[2] + under;
    pen.font = font(n);
    let lines = 0;
    for (const part of plain(n).split('\n')) {
      let line = '';
      lines++;
      for (const word of part.split(' ')) {
        const next = line ? line + ' ' + word : word;
        if (line && pen.measureText(next).width > w - p[1] - p[3]) { lines++; line = word; } else line = next;
      }
    }
    return p[0] + p[2] + lines * n.TextSize * 1.2;
  }
  function put(n, x, y, w, h, parent) {
    const el = document.createElement('div'), st = el.style;
    Object.assign(st, { position: 'absolute', left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', boxSizing: 'border-box', zIndex: n.ZIndex });
    if (n.class === 'ScrollingFrame' || n.ClipsDescendants) st.overflow = 'hidden';
    if (n.class === 'ScrollingFrame') el.dataset.scrolls = '';
    if (n.class === 'TextButton') el.dataset.button = n.Text || n.name;
    const corner = kids(n, 'UICorner')[0], stroke = kids(n, 'UIStroke')[0], grad = kids(n, 'UIGradient')[0];
    if (corner) st.borderRadius = (corner.CornerRadius[0] ? Math.min(w, h) * corner.CornerRadius[0] : corner.CornerRadius[1]) + 'px';
    if (n.BackgroundTransparency < 1) {
      const a = 1 - n.BackgroundTransparency, tint = n.BackgroundColor3.map(v => v / 255);
      st.background = grad ? `linear-gradient(${grad.Rotation + 90}deg,${grad.Color.map(p => `rgba(${p.slice(1).map((v, i) => v * tint[i])},${a}) ${p[0] * 100}%`)})` : `rgba(${n.BackgroundColor3},${a})`;
    }
    if (stroke && stroke.Enabled !== false) st.boxShadow = `0 0 0 ${stroke.Thickness}px ${rgb(stroke.Color)}`;
    if (n.Rotation) st.transform = `rotate(${n.Rotation}deg)`;
    if (n.class === 'ImageLabel') {
      const key = n.Image.replace('rbxassetid://', ''), url = `url(${images[key]})`;
      if (n.ScaleType === 'Slice') {
        const c = n.SliceCenter, k = n.name === 'Art' && /^Button/.test(key) ? h / sizes[key][1] : n.SliceScale, // Art.buttonFace fits it to the button
          full = sizes[key];
        const e = [c[1], full[0] - c[2], full[1] - c[3], c[0]];
        Object.assign(st, { borderStyle: 'solid', borderWidth: e.map(v => v * k + 'px').join(' '), borderImage: `${url} ${e.join(' ')} fill` });
        if (n.name === 'Art' && n.ImageColor3 && Math.min(...n.ImageColor3) < 255) st.filter = n.ImageColor3[0] > n.ImageColor3[1] ? 'hue-rotate(-32deg) brightness(.85)' : 'brightness(.7)'; // about the tint
      } else if (n.ScaleType === 'Tile') Object.assign(st, { backgroundImage: url, backgroundSize: `${w}px ${n.TileSize[3]}px` });
      else Object.assign(st, { background: `${url} center/contain no-repeat`, transform: n.ImageRectSize[0] < 0 ? 'scaleX(-1)' : '' });
    }
    if (n.class === 'ViewportFrame') {
      st.background = `url(${images[n.name.startsWith('View_') ? n.name.slice(5) : parent.name.replace('Slot_', '')]}) center/contain no-repeat`;
      if (n.ImageColor3 && !Math.max(...n.ImageColor3)) Object.assign(st, { filter: 'brightness(0)', opacity: 1 - n.ImageTransparency });
    }
    if (n.class === 'TextBox' && !n.Text) n = { ...n, Text: n.PlaceholderText };
    if (typeof n.Text === 'string' && n.Text && !n.TextTransparency) {
      const t = document.createElement('div'), p = pad(n);
      if (n.TextScaled) { // the largest that fits on one line
        const most = kids(n, 'UITextSizeConstraint')[0]; // in pixels of the screen, not of the scaled menu
        n.TextSize = Math.floor(Math.min(h, most ? most.MaxTextSize / scale : 100));
        for (; n.TextSize > 1; n.TextSize--) { pen.font = font(n); if (pen.measureText(plain(n)).width <= w) break; }
      }
      if (n.RichText) t.innerHTML = n.Text.replace(/<font([^>]*)>/g, (_, a) => `<span style="${(a.match(/color="([^"]*)"/) || [, ''])[1] && 'color:' + a.match(/color="([^"]*)"/)[1]};${/size="/.test(a) ? 'font-size:' + a.match(/size="([^"]*)"/)[1] + 'px' : ''}">`).replace(/<\/font>/g, '</span>');
      else t.textContent = n.Text;
      Object.assign(t.style, { position: 'absolute', inset: `${p[0]}px ${p[1]}px ${p[2]}px ${p[3]}px`, font: font(n), lineHeight: n.TextSize * 1.2 * (n.LineHeight || 1) + 'px', display: 'flow-root', alignContent: { Top: 'start', Bottom: 'end' }[n.TextYAlignment] || 'center', color: rgb(n.TextColor3), textAlign: n.TextXAlignment.toLowerCase(), whiteSpace: n.TextWrapped ? 'pre-wrap' : 'pre', overflow: n.TextTruncate === 'AtEnd' ? 'hidden' : 'visible', textOverflow: 'ellipsis' });
      el.append(t);
    }
    const list = kids(n, 'UIListLayout')[0], grid = kids(n, 'UIGridLayout')[0], p = pad(n);
    const shown = n.children.filter(k => (isGui(k) || k.class === 'ViewportFrame') && k.Visible);
    const iw = w - p[1] - p[3], ih = h - p[0] - p[2];
    const share = { Left: 0, Top: 0, Center: .5, Right: 1, Bottom: 1 };
    if (list || grid) shown.sort((a, b) => a.LayoutOrder - b.LayoutOrder);
    if (list && list.FillDirection === 'Vertical') {
      let cy = p[0];
      for (const k of shown) {
        const [kw, kh] = sizeOf(k, iw, ih);
        put(k, p[3] + (iw - kw) * share[list.HorizontalAlignment], cy, kw, kh, n).to(el);
        cy += kh + list.Padding[1];
      }
    } else if (list) {
      const sizes = shown.map(k => sizeOf(k, iw, ih)), gap = list.Padding[1];
      const all = sizes.reduce((t, s) => t + s[0], 0) + gap * (shown.length - 1);
      let cx = p[3] + (n.class === 'ScrollingFrame' ? 0 : (iw - all) * share[list.HorizontalAlignment]);
      shown.forEach((k, i) => { put(k, cx, p[0] + (ih - sizes[i][1]) * share[list.VerticalAlignment], ...sizes[i], n).to(el); cx += sizes[i][0] + gap; });
    } else if (grid) {
      const cw = grid.CellSize[0] * iw + grid.CellSize[1], ch = grid.CellSize[3], g = grid.CellPadding[1], gy = grid.CellPadding[3], cols = Math.max(1, Math.floor((iw + g) / (cw + g))), rows = Math.ceil(shown.length / cols);
      shown.forEach((k, i) => {
        const across = Math.min(cols, shown.length) * (cw + g) - g, down = rows * (ch + gy) - gy;
        put(k, p[3] + (iw - across) * share[grid.HorizontalAlignment] + (i % cols) * (cw + g), p[0] + (n.class === 'ScrollingFrame' ? 0 : (ih - down) * share[grid.VerticalAlignment]) + Math.floor(i / cols) * (ch + gy), cw, ch, n).to(el);
      });
    } else for (const k of shown) {
      const [kw, kh] = sizeOf(k, iw, ih), q = k.Position, a = k.AnchorPoint || [0, 0];
      const by = kids(k, 'UIScale')[0]?.Scale ?? 1;
      const made = put(k, p[3] + q[0] * iw + q[1] - a[0] * kw * by, p[0] + q[2] * ih + q[3] - a[1] * kh * by, kw, kh, n);
      made.to(el);
      if (by !== 1) Object.assign(el.lastChild.style, { transformOrigin: '0 0', transform: `scale(${by})` });
    }
    st.isolation = 'isolate';
    return { to: e => e.append(el) };
  }
  document.body.style.cssText = `margin:0;width:${width}px;height:${height}px;overflow:hidden;position:relative;background:#7fae5a url(${images[back]}) center/cover`;
  const layer = (n, x, y, w, h) => {
    const div = document.createElement('div');
    div.style.cssText = `position:absolute;left:${x}px;top:${y}px;transform-origin:0 0;transform:scale(${scale})`;
    put(n, 0, 0, w, h, null).to(div);
    document.body.append(div);
  };
  if (bar) layer(bar, at[0] - bar.Size[1] * scale / 2, at[1] - bar.Size[3] * scale / 2, bar.Size[1], bar.Size[3]);
  for (const root of tree.children.filter(k => k.name === 'Root')) layer({ ...root, children: root.children.filter(k => k.class !== 'UIScale') }, 0, root.full ? 0 : top, width / scale, (height - (root.full ? 0 : top)) / scale);
}

(async () => {
  const browser = await chromium.launch();
  for (const [name, s] of Object.entries(screens)) {
    if (name === 'bar') continue;
    const phone = name.includes('phone');
    const page = await browser.newPage({ viewport: { width: s.width, height: s.height }, deviceScaleFactor: 2 });
    await page.setContent(`<style>${faces}</style>`);
    await page.evaluate(() => Promise.all([...document.fonts].map(f => f.load())));
    await page.evaluate(draw, { ...s, images, sizes, back: phone ? 'farm_phone' : 'farm_pc', bar: phone || name.endsWith('placing') ? null : screens.bar, at: phone ? [575, 170] : [872, 320] });
    // A button that nobody can press: it, or the scrolling area that it is in, sticks out of the screen.
    const lost = await page.evaluate(() => [...document.querySelectorAll('[data-button]')].filter(b => {
      let area = b; // the outermost scrolling area
      for (let up = b; up; up = up.parentElement) if ('scrolls' in up.dataset) area = up;
      const box = area.getBoundingClientRect();
      return box.left < -8 || box.top < -8 || box.right > innerWidth + 8 || box.bottom > innerHeight + 8;
    }).map(b => b.dataset.button));
    if (lost.length) { console.log(`${name}: off the screen: ${lost.join(', ')}`); process.exitCode = 1; }
    await page.screenshot({ path: path.join(out, name + '.png') });
  }
  await browser.close();
})();
