"use strict";

// Frame number, not wall time, drives every animated property.
function draw(ctx, options, frame) {
  const {title, subtitle, accent, image} = options;
  const t = frame / 30;
  const intro = 1 - Math.pow(1 - Math.min(1, t * 2.8), 3);
  ctx.fillStyle = "#101922";
  ctx.fillRect(0, 0, 1080, 1920);
  ctx.save();
  ctx.translate(540, 774);
  ctx.rotate(t * 0.15);
  ctx.strokeStyle = accent;
  for (let i = 0; i < 30; i++) {
    ctx.rotate(Math.PI / 15);
    ctx.lineWidth = i % 5 ? 6 : 18;
    ctx.globalAlpha = 0.22 + 0.1 * Math.cos(i + t * 4);
    ctx.beginPath();
    ctx.moveTo(0, 235);
    ctx.lineTo(0, 290 + 140 * Math.cos(i * 7 - t * 2));
    ctx.stroke();
  }
  ctx.restore();
  ctx.save();
  ctx.translate(540, 774 + 17 * Math.sin(t * 3));
  ctx.scale(0.6 + 0.4 * intro, 0.6 + 0.4 * intro);
  ctx.fillStyle = accent;
  ctx.beginPath();
  ctx.arc(0, 0, 215, 0, 2 * Math.PI);
  ctx.fill();
  if (image) {
    const s = 330 / Math.max(image.width, image.height);
    ctx.drawImage(image, -image.width*s/2, -image.height*s/2, image.width*s, image.height*s);
  } else {
    ctx.fillStyle = "#101922";
    for (let i = 0; i < 9; i++) {
      const h = 54 + 160 * Math.abs(Math.sin(t * 4 + i * 0.75));
      ctx.fillRect(i * 34 - 146, -h/2, 20, h);
    }
  }
  ctx.restore();
  ctx.textAlign = "center";
  ctx.fillStyle = "#fffaf0";
  ctx.font = "900 120px system-ui";
  ctx.fillText(title, 540, 1272 - 55 * intro, 926);
  ctx.font = "500 52px system-ui";
  ctx.fillStyle = accent;
  ctx.fillText(subtitle, 540, 1336 - 18 * intro, 896);
}

async function exportFrames(directory, canvas, options, report) {
  for await (const name of directory.keys()) {
    throw new Error("Select an empty output folder.");
  }
  const count = options.seconds * 30;
  let total = 0;
  for (let i = 0; i < count; i++) {
    draw(canvas.getContext("2d"), options, i);
    const png = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
    if (!png || (total += png.size) > 512 * 1024 * 1024) {
      throw new Error("Cannot save this sequence. Try smaller artwork or fewer seconds.");
    }
    const name = "frame-" + String(i+1).padStart(6, "0") + ".png";
    const file = await directory.getFileHandle(name, {create:true});
    const stream = await file.createWritable();
    try {
      await stream.write(png);
      await stream.close();
    } catch (error) {
      await stream.abort().catch(() => {});
      throw error;
    }
    report(i+1, count);
  }
}

function bind() {
  const one = selector => document.querySelector(selector);
  const canvas = one("canvas"), ctx = canvas.getContext("2d");
  const info = one("output");
  let artwork, animation;
  const settings = () => ({
    title: one("#title").value, subtitle: one("#subtitle").value,
    accent: one("#accent").value, image: artwork,
    seconds: Math.max(2, Math.min(8, Math.round(Number(one("#seconds").value) || 3)))
  });
  function show() {
    cancelAnimationFrame(animation);
    draw(ctx, settings(), 30);
  }
  one("section").oninput = show;
  one("#image").onchange = async event => {
    const file = event.target.files[0];
    artwork?.close();
    artwork = null;
    if (file) {
      if (!["image/jpeg", "image/png"].includes(file.type) || file.size > 8000000) {
        info.textContent = "Choose a PNG or JPEG below 8 MB.";
      } else {
        try { artwork = await createImageBitmap(file); }
        catch { info.textContent = "Artwork could not be decoded."; }
      }
    }
    show();
  };
  one("#preview").onclick = () => {
    show();
    const options = settings(), start = performance.now();
    function play(now) {
      const frame = Math.max(0, Math.floor((now - start)*0.03));
      if (frame >= options.seconds*30) return;
      draw(ctx, options, frame);
      animation = requestAnimationFrame(play);
    }
    animation = requestAnimationFrame(play);
  };
  one("#export").onclick = async () => {
    if (!window.showDirectoryPicker) {
      info.textContent = "Open in a desktop browser with directory picker support.";
      return;
    }
    const controls = document.querySelectorAll("input,button");
    controls.forEach(el => el.disabled = true);
    show();
    try {
      const dir = await window.showDirectoryPicker({mode:"readwrite"});
      await exportFrames(dir, canvas, settings(), (i, n) => info.textContent = i + " / " + n);
      info.textContent = "Saved. Import the sequence with capture.py frames.";
    } catch (e) {
      info.textContent = e.name === "AbortError" ? "Cancelled." : e.message;
    } finally {
      controls.forEach(el => el.disabled = false);
    }
  };
  show();
}

if (typeof document !== "undefined") bind();
if (typeof module !== "undefined") module.exports = {draw, exportFrames};
