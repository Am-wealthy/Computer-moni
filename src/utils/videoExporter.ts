import type { RoomPointer, RoomProject } from '../types/studio';
import {
  computeSceneTimeline,
  getCornerAnchorPoint,
  resolvePlaybackState,
  CATEGORY_LABELS,
} from './studioMath';

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function drawCoverImage(
  ctx: CanvasRenderingContext2D,
  img: HTMLImageElement,
  w: number,
  h: number,
  zoom = 1
) {
  const imgRatio = img.width / img.height;
  const targetRatio = w / h;
  let drawW = w;
  let drawH = h;

  if (imgRatio > targetRatio) {
    drawW = h * imgRatio;
  } else {
    drawH = w / imgRatio;
  }
  drawW *= zoom;
  drawH *= zoom;
  const offsetX = (w - drawW) / 2;
  const offsetY = (h - drawH) / 2;
  ctx.drawImage(img, offsetX, offsetY, drawW, drawH);
}

function drawFallbackFrame(
  ctx: CanvasRenderingContext2D,
  title: string,
  w: number,
  h: number
) {
  const grad = ctx.createLinearGradient(0, 0, w, h);
  grad.addColorStop(0, '#1e1f29');
  grad.addColorStop(1, '#111218');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  ctx.save();
  ctx.strokeStyle = 'rgba(217, 155, 38, 0.35)';
  ctx.lineWidth = 2;
  drawRoundedRect(ctx, w * 0.14, h * 0.24, w * 0.72, h * 0.52, 18);
  ctx.stroke();

  const fitted = fitCanvasText(ctx, title, w * 0.62, 140, {
    maxFontSize: 42,
    minFontSize: 20,
    fontFamily: '"Bricolage Grotesque", sans-serif',
    fontWeight: '700',
    lineHeightRatio: 1.2,
  });
  ctx.font = fitted.font;
  ctx.fillStyle = '#F4F4F2';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const startY = h / 2 - ((fitted.lines.length - 1) * fitted.lineHeight) / 2;
  fitted.lines.forEach((line, idx) => {
    ctx.fillText(line, w / 2, startY + idx * fitted.lineHeight);
  });
  ctx.restore();
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function wrapText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number
): string[] {
  const words = text.split(/\s+/);
  const lines: string[] = [];
  let line = '';
  for (const word of words) {
    const candidate = line ? `${line} ${word}` : word;
    if (ctx.measureText(candidate).width <= maxWidth) {
      line = candidate;
    } else {
      if (line) lines.push(line);
      line = word;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function fitCanvasText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
  maxHeight: number,
  opts: {
    maxFontSize: number;
    minFontSize: number;
    fontFamily: string;
    fontWeight: string;
    lineHeightRatio?: number;
  }
): { font: string; lines: string[]; fontSize: number; lineHeight: number } {
  const ratio = opts.lineHeightRatio ?? 1.25;
  const safeW = Math.max(40, maxWidth);
  const safeH = Math.max(18, maxHeight);
  const clean = text.replace(/\s+/g, ' ').trim();

  for (let size = opts.maxFontSize; size >= opts.minFontSize; size -= 1) {
    const font = `${opts.fontWeight} ${size}px ${opts.fontFamily}`;
    ctx.font = font;
    const rawLines = wrapText(ctx, clean, safeW);
    const wrapped: string[] = [];
    for (const line of rawLines) {
      if (ctx.measureText(line).width <= safeW) {
        wrapped.push(line);
      } else {
        // Hard-break single long token so zero characters overflow
        let chunk = '';
        for (const ch of line) {
          if (ctx.measureText(chunk + ch).width <= safeW || !chunk) {
            chunk += ch;
          } else {
            wrapped.push(chunk);
            chunk = ch;
          }
        }
        if (chunk) wrapped.push(chunk);
      }
    }
    const lineHeight = Math.round(size * ratio);
    const totalHeight = wrapped.length * lineHeight;
    if (totalHeight <= safeH) {
      return { font, lines: wrapped, fontSize: size, lineHeight };
    }
  }

  const fontSize = opts.minFontSize;
  const font = `${opts.fontWeight} ${fontSize}px ${opts.fontFamily}`;
  ctx.font = font;
  const lineHeight = Math.round(fontSize * ratio);
  const maxLines = Math.max(1, Math.floor(safeH / lineHeight));
  const lines = wrapText(ctx, clean, safeW).slice(0, maxLines);
  return { font, lines, fontSize, lineHeight };
}

function drawCenterBanner(
  ctx: CanvasRenderingContext2D,
  kicker: string,
  headline: string,
  w: number,
  h: number,
  yPos: number
) {
  const boxW = Math.min(720, w - 160);
  const boxH = 128;
  const bx = (w - boxW) / 2;
  const by = Math.max(48, Math.min(h - boxH - 110, yPos));

  ctx.save();
  ctx.fillStyle = 'rgba(13, 13, 18, 0.90)';
  drawRoundedRect(ctx, bx, by, boxW, boxH, 16);
  ctx.fill();
  ctx.strokeStyle = 'rgba(217, 155, 38, 0.85)';
  ctx.lineWidth = 2;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'top';
  const kFit = fitCanvasText(ctx, kicker.toUpperCase(), boxW - 56, 22, {
    maxFontSize: 13,
    minFontSize: 10,
    fontFamily: '"Plus Jakarta Sans", sans-serif',
    fontWeight: '700',
  });
  ctx.font = kFit.font;
  ctx.fillStyle = '#D99B26';
  ctx.fillText(kFit.lines[0] ?? '', w / 2, by + 18);

  const hFit = fitCanvasText(ctx, headline, boxW - 56, boxH - 58, {
    maxFontSize: 30,
    minFontSize: 16,
    fontFamily: '"Bricolage Grotesque", sans-serif',
    fontWeight: '700',
    lineHeightRatio: 1.18,
  });
  ctx.font = hFit.font;
  ctx.fillStyle = '#F8F8F5';
  const startY = by + 44 + Math.max(0, (boxH - 58 - hFit.lines.length * hFit.lineHeight) / 2);
  hFit.lines.forEach((line, idx) => {
    ctx.fillText(line, w / 2, startY + idx * hFit.lineHeight);
  });
  ctx.restore();
}

function drawItemPreviewCard(
  ctx: CanvasRenderingContext2D,
  pointer: RoomPointer,
  w: number,
  h: number
) {
  const cardW = 356;
  const padX = 20;
  const innerW = cardW - padX * 2;
  const margin = 36;
  const corner = pointer.item.previewCorner;

  // Measure auto-fitted text blocks first so nothing ever clips outside the card
  const nameFit = fitCanvasText(ctx, pointer.item.itemName, innerW, 52, {
    maxFontSize: 20,
    minFontSize: 13,
    fontFamily: '"Bricolage Grotesque", sans-serif',
    fontWeight: '700',
    lineHeightRatio: 1.18,
  });
  const materialFit = fitCanvasText(ctx, pointer.item.materialNote, innerW, 34, {
    maxFontSize: 13,
    minFontSize: 10,
    fontFamily: '"Plus Jakarta Sans", sans-serif',
    fontWeight: '400',
    lineHeightRatio: 1.25,
  });
  const blendFit = fitCanvasText(ctx, pointer.item.blendReason, innerW, 44, {
    maxFontSize: 12,
    minFontSize: 10,
    fontFamily: '"Plus Jakarta Sans", sans-serif',
    fontWeight: '400',
    lineHeightRatio: 1.28,
  });

  const cardH = Math.max(
    158,
    38 +
      nameFit.lines.length * nameFit.lineHeight +
      6 +
      materialFit.lines.length * materialFit.lineHeight +
      6 +
      blendFit.lines.length * blendFit.lineHeight +
      38
  );

  const x = corner.includes('left') ? margin : w - cardW - margin;
  const y = corner.includes('top') ? margin + 12 : h - cardH - 122;

  // Dashed leader curve to the exact pointer pin
  const anchor = getCornerAnchorPoint(corner);
  const startX = (anchor.x / 100) * w;
  const startY = (anchor.y / 100) * h;
  const endX = (pointer.x / 100) * w;
  const endY = (pointer.y / 100) * h;

  ctx.save();
  ctx.strokeStyle = '#D99B26';
  ctx.lineWidth = 2.5;
  ctx.setLineDash([8, 6]);
  ctx.beginPath();
  ctx.moveTo(startX, startY);
  ctx.bezierCurveTo(
    startX + (endX - startX) * 0.45,
    startY,
    endX - (endX - startX) * 0.25,
    endY,
    endX,
    endY
  );
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();

  // Dark editorial card background
  ctx.save();
  ctx.fillStyle = 'rgba(15, 15, 19, 0.94)';
  drawRoundedRect(ctx, x, y, cardW, cardH, 12);
  ctx.fill();
  ctx.strokeStyle = 'rgba(217, 155, 38, 0.65)';
  ctx.lineWidth = 1.5;
  ctx.stroke();

  ctx.textBaseline = 'top';
  // Category & "Coming Up" kicker
  const kickerFit = fitCanvasText(
    ctx,
    `COMING UP  ·  ${CATEGORY_LABELS[pointer.item.category]}`,
    innerW,
    18,
    {
      maxFontSize: 11,
      minFontSize: 9,
      fontFamily: '"Plus Jakarta Sans", sans-serif',
      fontWeight: '600',
    }
  );
  ctx.fillStyle = '#D99B26';
  ctx.font = kickerFit.font;
  ctx.fillText(kickerFit.lines[0] ?? '', x + padX, y + 16);

  let cursorY = y + 36;
  ctx.fillStyle = '#F4F4F2';
  ctx.font = nameFit.font;
  nameFit.lines.forEach((line) => {
    ctx.fillText(line, x + padX, cursorY);
    cursorY += nameFit.lineHeight;
  });

  cursorY += 5;
  ctx.fillStyle = '#A6A6AF';
  ctx.font = materialFit.font;
  materialFit.lines.forEach((line) => {
    ctx.fillText(line, x + padX, cursorY);
    cursorY += materialFit.lineHeight;
  });

  cursorY += 6;
  ctx.fillStyle = '#DCDCD8';
  ctx.font = blendFit.font;
  blendFit.lines.forEach((line) => {
    ctx.fillText(line, x + padX, cursorY);
    cursorY += blendFit.lineHeight;
  });

  const footerY = y + cardH - 22;
  // Swatch dots + estimated price
  pointer.item.swatches.slice(0, 4).forEach((hex, idx) => {
    ctx.fillStyle = hex;
    ctx.beginPath();
    ctx.arc(x + padX + 8 + idx * 22, footerY, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.28)';
    ctx.lineWidth = 1;
    ctx.stroke();
  });

  if (pointer.item.estimatedPrice) {
    ctx.fillStyle = '#F4F4F2';
    ctx.font = '500 12px "IBM Plex Mono", monospace';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(pointer.item.estimatedPrice, x + cardW - padX, footerY);
    ctx.textAlign = 'left';
  }
  ctx.restore();
}

export interface ExportProgress {
  progress: number;
  label: string;
}

export async function renderProjectToWebM(
  project: RoomProject,
  onProgress: (p: ExportProgress) => void,
  signal?: AbortSignal
): Promise<Blob> {
  if (typeof MediaRecorder === 'undefined') {
    throw new Error('This browser does not support in-browser WebM video recording.');
  }

  const width = 1280;
  const height = 720;
  const fps = 24;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    throw new Error('Unable to initialize canvas rendering context.');
  }

  onProgress({ progress: 5, label: 'Loading room frames…' });
  const images = await Promise.all(project.scenes.map((s) => loadImage(s.imageUrl)));

  const { totalSec } = computeSceneTimeline(project.scenes);
  const mimeCandidates = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
  const selectedMime = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m)) ?? 'video/webm';

  const stream = canvas.captureStream(fps);
  const recorder = new MediaRecorder(stream, {
    mimeType: selectedMime,
    videoBitsPerSecond: 4_500_000,
  });

  const chunks: BlobPart[] = [];
  recorder.ondataavailable = (e) => {
    if (e.data && e.data.size > 0) chunks.push(e.data);
  };

  const recordingDone = new Promise<Blob>((resolve, reject) => {
    recorder.onstop = () => resolve(new Blob(chunks, { type: selectedMime }));
    recorder.onerror = () => reject(new Error('Video recording encountered an error.'));
  });

  recorder.start();

  // Render in real-time-friendly fast frames (~2x playback step with smooth timing)
  const stepSec = 1 / fps;
  let t = 0;

  while (t <= totalSec) {
    if (signal?.aborted) {
      recorder.stop();
      throw new Error('Export cancelled.');
    }

    const state = resolvePlaybackState(project.scenes, t);
    const scene = project.scenes[state.sceneIndex];
    const baseImg = images[state.sceneIndex];
    const nextImg = images[state.sceneIndex + 1] ?? null;

    ctx.fillStyle = '#0b0b0e';
    ctx.fillRect(0, 0, width, height);

    // Subtle zoompan push-in so every frame stays dynamic & corner edges stay cropped cleanly
    const zoomFactor = 1.03 + state.progressInScene * 0.05;
    if (baseImg) {
      drawCoverImage(ctx, baseImg, width, height, zoomFactor);
    } else {
      drawFallbackFrame(ctx, scene.title, width, height);
    }

    // Smooth crossfade reveal when the scene applies changes to the entire room
    if (state.showAppliedNextImage && nextImg) {
      ctx.save();
      ctx.globalAlpha = 0.96;
      drawCoverImage(ctx, nextImg, width, height, 1.03);
      ctx.restore();

      ctx.save();
      ctx.fillStyle = 'rgba(13, 13, 16, 0.85)';
      drawRoundedRect(ctx, width / 2 - 120, 28, 240, 38, 8);
      ctx.fill();
      ctx.fillStyle = '#D99B26';
      ctx.font = '600 13px "Plus Jakarta Sans", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('Changes Applied to Room', width / 2, 52);
      ctx.restore();
    }

    // Opening hook title card strictly at 0:00 (Rule 5)
    if (t < 2.2) {
      drawCenterBanner(ctx, 'Transformation Preview', project.title, width, height, height / 2 - 64);
    }

    // Clean call-to-action banner at the end of the video (Rule 5)
    if (totalSec > 3.5 && t >= Math.max(0, totalSec - 2.6)) {
      drawCenterBanner(ctx, 'Final Reveal', 'Subscribe for More Transformations', width, height, height / 2 - 76);
    }

    // Draw scene header tag (subtle, editorial)
    ctx.save();
    const gradTop = ctx.createLinearGradient(0, 0, 0, 96);
    gradTop.addColorStop(0, 'rgba(0,0,0,0.58)');
    gradTop.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = gradTop;
    ctx.fillRect(0, 0, width, 96);
    ctx.fillStyle = '#F4F4F2';
    ctx.font = '600 15px "Bricolage Grotesque", sans-serif';
    ctx.fillText(`${project.title}  ·  Stage ${state.sceneIndex + 1}: ${scene.title}`, 32, 36);
    ctx.restore();

    // Draw active pointer & item-first preview card
    if (state.activePointerId) {
      const pointer = scene.pointers.find((p) => p.id === state.activePointerId);
      if (pointer) {
        if (state.phase === 'item_preview') {
          drawItemPreviewCard(ctx, pointer, width, height);
        }

        const px = (pointer.x / 100) * width;
        const py = (pointer.y / 100) * height;

        // Subtle focus ring
        ctx.save();
        ctx.strokeStyle = 'rgba(217, 155, 38, 0.65)';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(px, py, 24 + Math.sin(t * 5) * 4, 0, Math.PI * 2);
        ctx.stroke();

        // Pin circle
        ctx.fillStyle = '#D99B26';
        ctx.beginPath();
        ctx.arc(px, py, 16, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#0B0B0E';
        ctx.font = '700 14px "IBM Plex Mono", monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(state.activePointerIndex + 1), px, py + 1);

        // Pin label chip
        ctx.font = '600 13px "Plus Jakarta Sans", sans-serif';
        const labelW = ctx.measureText(pointer.label).width + 22;
        const lx = Math.min(width - labelW - 18, Math.max(18, px - labelW / 2));
        const ly = py + 28 < height - 120 ? py + 26 : py - 54;
        ctx.fillStyle = 'rgba(13, 13, 16, 0.88)';
        drawRoundedRect(ctx, lx, ly, labelW, 28, 6);
        ctx.fill();
        ctx.fillStyle = '#F4F4F2';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(pointer.label, lx + 11, ly + 14);
        ctx.restore();
      }
    }

    // Bottom auto-fitted subtitle scrim (no clipped lines)
    if (state.captionText) {
      ctx.save();
      const gradBot = ctx.createLinearGradient(0, height - 160, 0, height);
      gradBot.addColorStop(0, 'rgba(0,0,0,0)');
      gradBot.addColorStop(1, 'rgba(0,0,0,0.90)');
      ctx.fillStyle = gradBot;
      ctx.fillRect(0, height - 160, width, 160);

      const subFit = fitCanvasText(ctx, state.captionText, width - 160, 74, {
        maxFontSize: 20,
        minFontSize: 13,
        fontFamily: '"Plus Jakarta Sans", sans-serif',
        fontWeight: '500',
        lineHeightRatio: 1.3,
      });
      ctx.font = subFit.font;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillStyle = '#F4F4F2';
      const subStartY = height - 24 - subFit.lines.length * subFit.lineHeight;
      subFit.lines.forEach((line, idx) => {
        ctx.fillText(line, width / 2, subStartY + idx * subFit.lineHeight);
      });
      ctx.restore();
    }

    const pct = Math.min(98, Math.round(10 + (t / Math.max(1, totalSec)) * 88));
    onProgress({ progress: pct, label: `Rendering frame ${Math.round(t * fps)} / ${Math.round(totalSec * fps)}…` });

    // Let MediaRecorder capture the painted frame
    await new Promise((r) => setTimeout(r, Math.round(1000 / fps)));
    t += stepSec;
  }

  recorder.stop();
  const blob = await recordingDone;
  onProgress({ progress: 100, label: 'Video ready to download.' });
  return blob;
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}
