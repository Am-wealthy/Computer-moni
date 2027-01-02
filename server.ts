import express from 'express';
import dotenv from 'dotenv';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { GoogleGenAI } from '@google/genai';

dotenv.config();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PORT = Number(process.env.PORT || 3000);
const isProduction = process.env.NODE_ENV === 'production';

// Shared Gemini client for text/JSON script drafting (gemini-helium)
const ai = new GoogleGenAI({
  apiKey: process.env.GEMINI_API_KEY,
  httpOptions: { headers: { 'User-Agent': 'aistudio-build' } },
});

// Dedicated v1beta client required for Gemini 3.8 TTS
const audioAi = new GoogleGenAI({
  apiKey: process.env.GEMINI_API_KEY,
  apiVersion: 'v1beta',
  httpOptions: { headers: { 'User-Agent': 'aistudio-build' } },
});

const ALLOWED_VOICES = ['Kore', 'Puck', 'Charon', 'Fenrir', 'Zephyr'] as const;

function formatApiError(err: unknown): { status: number; message: string } {
  const raw = err as { status?: number; message?: string };
  const msg = raw?.message || 'Unexpected AI service error.';
  if (msg.includes('API_KEY_INVALID') || msg.includes('PERMISSION_DENIED') || raw?.status === 403) {
    return {
      status: 403,
      message: 'Please check your Gemini API key in Settings > Secrets.',
    };
  }
  if (msg.includes('RESOURCE_EXHAUSTED') || raw?.status === 429) {
    return {
      status: 429,
      message: 'API quota reached. Wait a moment or update your key in Settings > Secrets.',
    };
  }
  if (msg.includes('GEMINI_API_KEY') || !process.env.GEMINI_API_KEY) {
    return {
      status: 400,
      message: 'No Gemini API key is configured. Set it in Settings > Secrets to generate scripts or voiceovers.',
    };
  }
  return {
    status: typeof raw?.status === 'number' && raw.status >= 400 && raw.status < 600 ? raw.status : 500,
    message: msg,
  };
}

function isValidVoice(value: unknown): value is (typeof ALLOWED_VOICES)[number] {
  return typeof value === 'string' && ALLOWED_VOICES.includes(value as (typeof ALLOWED_VOICES)[number]);
}

const ALLOWED_POLLINATIONS_MODELS = [
  'black-forest-labs/flux.1-kontext-pro',
  'black-forest-labs/flux.2-klein-4b',
  'microsoft/mai-image-2.7-flash',
  'microsoft/mai-image-2.7',
  'black-forest-labs/flux.2-flex',
] as const;

const ALLOWED_POLLINATIONS_MEDIA_HOSTS = new Set([
  'media.pollinations.ai',
  'image.pollinations.ai',
  'gen.pollinations.ai',
]);

const DATA_IMAGE_REGEX = /^data:(image\/(?:jpeg|jpg|png|webp));base64,([A-Za-z0-9+/=\s]+)$/i;
const SAFE_ROOM_PATH_REGEX = /^\/rooms\/([a-zA-Z0-9._-]+\.(?:jpg|jpeg|png|webp))$/i;
const MAX_INPUT_IMAGE_BYTES = 10 * 1024 * 1024;

function resolveImageInputToDataUrl(raw: unknown): { ok: true; dataUrl: string } | { ok: false; error: string } {
  if (typeof raw !== 'string' || !raw.trim()) {
    return { ok: false, error: 'A reference image is required.' };
  }
  const input = raw.trim();

  const dataMatch = DATA_IMAGE_REGEX.exec(input);
  if (dataMatch) {
    const mime = dataMatch[1].toLowerCase() === 'image/jpg' ? 'image/jpeg' : dataMatch[1].toLowerCase();
    const b64 = dataMatch[2].replace(/\s+/g, '');
    const estBytes = Math.floor((b64.length * 3) / 4);
    if (estBytes === 0 || estBytes > MAX_INPUT_IMAGE_BYTES) {
      return { ok: false, error: 'Reference image must be a valid image under 10 MB.' };
    }
    return { ok: true, dataUrl: `data:${mime};base64,${b64}` };
  }

  const roomMatch = SAFE_ROOM_PATH_REGEX.exec(input);
  if (roomMatch) {
    const roomsDir = path.resolve(__dirname, 'public', 'rooms');
    const resolved = path.resolve(roomsDir, roomMatch[1]);
    if (!resolved.startsWith(roomsDir + path.sep) || !fs.existsSync(resolved)) {
      return { ok: false, error: 'Selected room photo could not be found.' };
    }
    const stat = fs.statSync(resolved);
    if (!stat.isFile() || stat.size > MAX_INPUT_IMAGE_BYTES) {
      return { ok: false, error: 'Room photo is invalid or exceeds 10 MB.' };
    }
    const ext = path.extname(resolved).toLowerCase();
    const mime = ext === '.png' ? 'image/png' : ext === '.webp' ? 'image/webp' : 'image/jpeg';
    const b64 = fs.readFileSync(resolved).toString('base64');
    return { ok: true, dataUrl: `data:${mime};base64,${b64}` };
  }

  return {
    ok: false,
    error: 'Reference image must be an uploaded image data URL or one of the built-in room photos.',
  };
}

function sniffImageMime(buf: Buffer): string {
  if (buf.length >= 8 && buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47) {
    return 'image/png';
  }
  if (buf.length >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff) {
    return 'image/jpeg';
  }
  if (buf.length >= 12 && buf.subarray(0, 4).toString('ascii') === 'RIFF' && buf.subarray(8, 12).toString('ascii') === 'WEBP') {
    return 'image/webp';
  }
  return 'image/png';
}

async function startServer() {
  const app = express();
  app.use(express.json({ limit: '15mb' }));

  app.get('/api/health', (_req, res) => {
    res.json({
      ok: true,
      hasApiKey: Boolean(process.env.GEMINI_API_KEY),
      hasPollinationsKey: Boolean(process.env.POLLINATIONS_API_KEY?.trim()),
    });
  });

  // Draft YouTube voiceover script + pointer item blending notes with gemini-helium
  app.post('/api/ai/script', async (req, res) => {
    if (!process.env.GEMINI_API_KEY) {
      res.status(400).json({
        error: 'No Gemini API key is configured. Set it in Settings > Secrets to draft scripts.',
      });
      return;
    }

    const body = req.body ?? {};
    const roomTitle = typeof body.roomTitle === 'string' ? body.roomTitle.trim().slice(0, 120) : '';
    const sceneTitle = typeof body.sceneTitle === 'string' ? body.sceneTitle.trim().slice(0, 120) : '';
    const sceneSummary = typeof body.sceneSummary === 'string' ? body.sceneSummary.trim().slice(0, 300) : '';
    const nextSceneTitle = typeof body.nextSceneTitle === 'string' ? body.nextSceneTitle.trim().slice(0, 120) : '';
    const tone = typeof body.tone === 'string' ? body.tone.trim().slice(0, 80) : 'warm, conversational YouTube interior designer';
    const pointers = Array.isArray(body.pointers) ? body.pointers.slice(0, 8) : [];

    if (!roomTitle || !sceneTitle) {
      res.status(400).json({ error: 'Room title and stage title are required.' });
      return;
    }

    const pointerBrief = pointers
      .map(
        (p: { id?: string; label?: string; itemName?: string; materialNote?: string; x?: number; y?: number }, idx: number) =>
          `${idx + 1}. id="${String(p?.id ?? '')}" | Spot: "${String(p?.label ?? '').slice(0, 80)}" at (${Number(p?.x ?? 50)}%, ${Number(p?.y ?? 50)}%) | Item to introduce on screen first: "${String(p?.itemName ?? '').slice(0, 80)}" (${String(p?.materialNote ?? '').slice(0, 80)})`
      )
      .join('\n');

    const prompt = [
      `Write tight, engaging YouTube voiceover narration for a visual transformation breakdown.`,
      `Tone: ${tone}. Keep every line natural when spoken aloud—no emojis, no hashtags, no brackets.`,
      `Creative diversity: adapt boldly to the subject—never repeat a stale formula (consider paint/color shifts, ambient lighting, textures/materials, weather/daylight mood, tech upgrades, built-ins, or whole-environment shifts as fitting).`,
      `Project: ${roomTitle}`,
      `Current Stage: ${sceneTitle}`,
      `Stage Context: ${sceneSummary || 'Refining the space step by step so every transformation visibly lands and blends together.'}`,
      nextSceneTitle ? `Next Revealed Stage After Changes Are Applied: ${nextSceneTitle}` : 'This is the final revealed stage.',
      pointers.length > 0
        ? `Pointers to explain in order (the viewer sees each transformation card pop up on screen FIRST before the scene updates):\n${pointerBrief}`
        : `No individual pointers on this stage—write a strong summary intro line highlighting how the finished transformation blends together.`,
    ].join('\n\n');

    try {
      const interaction = await ai.interactions.create({
        model: 'gemini-helium',
        input: prompt,
        system_instruction:
          'You are a veteran YouTube creative director and scriptwriter. Write concise, spoken-ready narration covering diverse visual transformations (color, lighting, materials, tech, environment, and layout) without repetitive formulas.',
        generation_config: { thinking_level: 'low' },
        store: false,
        response_format: {
          type: 'text',
          mime_type: 'application/json',
          schema: {
            type: 'object',
            properties: {
              introLine: {
                type: 'string',
                description: '1-2 spoken sentences introducing this stage of the room.',
              },
              applyTransitionNote: {
                type: 'string',
                description: '1 crisp sentence spoken right before revealing the transformed room.',
              },
              pointerScripts: {
                type: 'array',
                items: {
                  type: 'object',
                  properties: {
                    id: { type: 'string', description: 'Exact pointer id from the input.' },
                    voiceoverLine: {
                      type: 'string',
                      description: '1-2 crisp spoken sentences explaining the spot and introducing the item on screen.',
                    },
                    blendReason: {
                      type: 'string',
                      description: 'Short rationale (under 14 words) explaining why this piece blends into the room.',
                    },
                  },
                  required: ['id', 'voiceoverLine', 'blendReason'],
                },
              },
            },
            required: ['introLine', 'applyTransitionNote', 'pointerScripts'],
          },
        },
      });

      const rawText = interaction.output_text?.trim();
      if (!rawText) {
        res.status(502).json({ error: 'The model returned an empty script. Please try again.' });
        return;
      }

      const parsed = JSON.parse(rawText);
      res.json(parsed);
    } catch (err) {
      console.error('[/api/ai/script] error:', err);
      const formatted = formatApiError(err);
      res.status(formatted.status).json({ error: formatted.message });
    }
  });

  // Generate a strict 3-step home makeover JSON plan (Base + 3 sequential steps)
  const MAKEOVER_ROOM_TYPES = [
    "Teenage Boy's Bedroom",
    "Teenage Girl's Bedroom",
    'Cluttered Living Room',
    'Messy Home Office',
    'Cramped Kitchen',
    'Master Suite',
  ] as const;

  const BASE_PROMPT_SUFFIX =
    'wide-angle interior photography, natural daylight, locked tripod camera, realistic textures.';

  app.post('/api/ai/makeover-plan', async (req, res) => {
    if (!process.env.GEMINI_API_KEY) {
      res.status(400).json({
        error: 'No Gemini API key is configured. Set it in Settings > Secrets to generate 3-step makeover plans.',
      });
      return;
    }

    const requestedRoom =
      typeof req.body?.roomType === 'string' ? req.body.roomType.trim().slice(0, 80) : '';
    const roomDescription =
      typeof req.body?.roomDescription === 'string' ? req.body.roomDescription.trim().slice(0, 500) : '';
    const issuesToFix =
      typeof req.body?.issuesToFix === 'string' ? req.body.issuesToFix.trim().slice(0, 500) : '';
    const paletteName =
      typeof req.body?.paletteName === 'string' ? req.body.paletteName.trim().slice(0, 120) : '';
    const paletteColors =
      typeof req.body?.paletteColors === 'string' ? req.body.paletteColors.trim().slice(0, 320) : '';
    const paletteLighting =
      typeof req.body?.paletteLighting === 'string' ? req.body.paletteLighting.trim().slice(0, 240) : '';

    const chosenRoom =
      requestedRoom && requestedRoom.toLowerCase() !== 'random'
        ? requestedRoom
        : MAKEOVER_ROOM_TYPES[Math.floor(Math.random() * MAKEOVER_ROOM_TYPES.length)];

    const directorPrompt = [
      roomDescription
        ? 'You are an expert interior design director and AI image-prompt engineer creating a 3-step home makeover video starting from an EXISTING real room photograph.'
        : 'You are an expert interior design director and AI image-prompt engineer creating a 3-step home makeover video.',
      `Room type for this run: ${chosenRoom}.`,
      roomDescription
        ? `What is currently in the photo: ${roomDescription}\nKey eyesores to remove or fix: ${issuesToFix || 'Remove visual clutter and harmonize mismatched colors.'}${paletteName ? `\nTarget Color-Harmony Palette (keep unique for this run): ${paletteName} — ${paletteColors}` : ''}${paletteLighting ? `\nTarget Lighting Mood: ${paletteLighting}` : ''}`
        : 'Start with the room fully furnished with beds, chairs, tables, and everyday items, but poorly arranged, mismatched, and cluttered. Transform it step-by-step into a cohesive, professionally designed space by removing clutter, swapping/rearranging furniture, and adding decor and lighting.',
      'Strict Rules for Visual Consistency:\n1. Lock the Architecture: The camera angle, window placement, doors, flooring, and ceiling must remain 100% identical across all 4 images (Base + 3 Steps).\n2. Sequential Editing: Each step must build directly on the previous image. Explicitly state what stays the same in every prompt.\n3. Exact Audio-Visual Match: The voiceover script for each step must describe only the exact visual change happening in that step (e.g., do not say "evening glow" if daylight is still coming through the window, and do not say "main wall" if the ceiling is also painted).',
      `Return strictly valid JSON with room_type, video_hook_badge (2-3 words ALL CAPS), base_image_prompt (ending with "${BASE_PROMPT_SUFFIX}"), hook_voiceover (max 15 words), steps (exactly 3 objects with card_title 2-3 words, action_type strictly one of "Remove & Refresh Walls" | "Swap & Rearrange Furniture" | "Add Decor & Lighting", image_edit_prompt starting with "Based on the previous image...", voiceover_script max 25 words), and outro_voiceover (max 10 words).`,
    ].join('\n\n');

    try {
      const interaction = await ai.interactions.create({
        model: 'gemini-helium',
        input: directorPrompt,
        system_instruction:
          'Return only strict JSON matching the requested 3-step home makeover schema. Keep architecture locked across all 4 images and ensure every voiceover line matches the exact visible change.',
        generation_config: { thinking_level: 'low' },
        store: false,
        response_format: {
          type: 'text',
          mime_type: 'application/json',
          schema: {
            type: 'object',
            properties: {
              room_type: { type: 'string' },
              video_hook_badge: { type: 'string' },
              base_image_prompt: { type: 'string' },
              hook_voiceover: { type: 'string' },
              steps: {
                type: 'array',
                items: {
                  type: 'object',
                  properties: {
                    card_title: { type: 'string' },
                    action_type: {
                      type: 'string',
                      enum: [
                        'Remove & Refresh Walls',
                        'Swap & Rearrange Furniture',
                        'Add Decor & Lighting',
                      ],
                    },
                    image_edit_prompt: { type: 'string' },
                    voiceover_script: { type: 'string' },
                  },
                  required: ['card_title', 'action_type', 'image_edit_prompt', 'voiceover_script'],
                },
              },
              outro_voiceover: { type: 'string' },
            },
            required: [
              'room_type',
              'video_hook_badge',
              'base_image_prompt',
              'hook_voiceover',
              'steps',
              'outro_voiceover',
            ],
          },
        },
      });

      const rawText = interaction.output_text?.trim();
      if (!rawText) {
        res.status(502).json({ error: 'The model returned an empty makeover plan. Please try again.' });
        return;
      }

      const parsed = JSON.parse(rawText) as Record<string, unknown>;
      const allowedActions = [
        'Remove & Refresh Walls',
        'Swap & Rearrange Furniture',
        'Add Decor & Lighting',
      ] as const;
      const trimWords = (value: unknown, maxWords: number, fallback: string) => {
        const words = (typeof value === 'string' && value.trim() ? value.trim() : fallback).split(/\s+/);
        return words.slice(0, maxWords).join(' ');
      };
      const basePromptRaw =
        typeof parsed.base_image_prompt === 'string' && parsed.base_image_prompt.trim()
          ? parsed.base_image_prompt.trim()
          : `Fully furnished ${chosenRoom.toLowerCase()} with mismatched, cluttered furniture and harsh overhead lighting.`;
      const baseImagePrompt = basePromptRaw.toLowerCase().endsWith(BASE_PROMPT_SUFFIX.toLowerCase())
        ? basePromptRaw
        : `${basePromptRaw.replace(/[.\s]+$/, '')}, ${BASE_PROMPT_SUFFIX}`;
      const rawSteps = Array.isArray(parsed.steps) ? parsed.steps : [];
      const steps = allowedActions.map((defaultAction, i) => {
        const entry = (rawSteps[i] && typeof rawSteps[i] === 'object' ? rawSteps[i] : {}) as Record<string, unknown>;
        const rawAction = typeof entry.action_type === 'string' ? entry.action_type.trim() : '';
        const actionType = (allowedActions as readonly string[]).includes(rawAction)
          ? rawAction
          : defaultAction;
        const editRaw =
          typeof entry.image_edit_prompt === 'string' ? entry.image_edit_prompt.trim() : '';
        const imageEditPrompt = editRaw.toLowerCase().startsWith('based on the previous image')
          ? editRaw
          : `Based on the previous image, keeping the camera angle, window placement, doors, flooring, and ceiling 100% identical, ${editRaw}`;
        return {
          card_title: trimWords(entry.card_title, 3, `Step ${i + 1}`),
          action_type: actionType,
          image_edit_prompt: imageEditPrompt,
          voiceover_script: trimWords(entry.voiceover_script, 25, `Applying ${defaultAction.toLowerCase()}.`),
        };
      });
      res.json({
        room_type: typeof parsed.room_type === 'string' && parsed.room_type.trim() ? parsed.room_type.trim() : chosenRoom,
        video_hook_badge: trimWords(parsed.video_hook_badge, 3, `${chosenRoom.split(' ')[0]} MAKEOVER`).toUpperCase(),
        base_image_prompt: baseImagePrompt,
        hook_voiceover: trimWords(parsed.hook_voiceover, 15, `Watch this ${chosenRoom.toLowerCase()} transform in three simple steps.`),
        steps,
        outro_voiceover: trimWords(parsed.outro_voiceover, 10, 'Subscribe for the next room makeover.'),
      });
    } catch (err) {
      console.error('[/api/ai/makeover-plan] error:', err);
      const formatted = formatApiError(err);
      res.status(formatted.status).json({ error: formatted.message });
    }
  });

  // Synthesize studio narration audio (WAV) using gemini-3.8-flash-lite-tts
  app.post('/api/ai/tts', async (req, res) => {
    if (!process.env.GEMINI_API_KEY) {
      res.status(400).json({
        error: 'No Gemini API key is configured. Set it in Settings > Secrets to generate voiceover audio.',
      });
      return;
    }

    const body = req.body ?? {};
    const text = typeof body.text === 'string' ? body.text.trim().slice(0, 1600) : '';
    const voice = isValidVoice(body.voice) ? body.voice : 'Kore';
    const style =
      typeof body.style === 'string' && body.style.trim()
        ? body.style.trim().slice(0, 120)
        : 'Warm, articulate YouTube interior design narrator with calm pacing';

    if (!text) {
      res.status(400).json({ error: 'Voiceover text cannot be empty.' });
      return;
    }

    try {
      const interaction = await audioAi.interactions.create({
        model: 'gemini-3.8-flash-lite-tts',
        input: [
          {
            type: 'text',
            text,
            annotations: [
              {
                type: 'speech_metadata',
                style,
              },
            ],
          },
        ],
        response_format: { type: 'audio' },
        generation_config: {
          speech_config: [
            {
              language: 'en-US',
              voice,
            },
          ],
        },
        store: false,
      });

      const audio = interaction.output_audio;
      if (!audio?.data) {
        res.status(502).json({
          error: `No audio returned (${interaction.status ?? 'unknown'}). Please try again.`,
        });
        return;
      }

      res.json({
        mimeType: audio.mime_type || 'audio/wav',
        dataUrl: `data:${audio.mime_type || 'audio/wav'};base64,${audio.data}`,
        voice,
      });
    } catch (err) {
      console.error('[/api/ai/tts] error:', err);
      const formatted = formatApiError(err);
      res.status(formatted.status).json({ error: formatted.message });
    }
  });

  // Iterative image-to-image editing via Pollinations (POST /v1/images/edits)
  app.post('/api/ai/pollinations-edit', async (req, res) => {
    const apiKey = process.env.POLLINATIONS_API_KEY?.trim();
    if (!apiKey) {
      res.status(400).json({
        error: 'No Pollinations API key is configured. Add POLLINATIONS_API_KEY in Settings > Secrets.',
      });
      return;
    }

    const body = req.body ?? {};
    const rawPrompt = typeof body.prompt === 'string' ? body.prompt.trim().slice(0, 4000) : '';
    if (!rawPrompt) {
      res.status(400).json({ error: 'Edit prompt cannot be empty.' });
      return;
    }

    const requestedModel =
      typeof body.model === 'string' ? body.model.trim() : ALLOWED_POLLINATIONS_MODELS[0];
    if (!(ALLOWED_POLLINATIONS_MODELS as readonly string[]).includes(requestedModel)) {
      res.status(400).json({ error: 'Unsupported Pollinations edit model selected.' });
      return;
    }

    const resolvedImg = resolveImageInputToDataUrl(body.imageDataUrl);
    if (!resolvedImg.ok) {
      res.status(400).json({ error: resolvedImg.error });
      return;
    }

    const seedRaw = body.seed;
    const seed =
      typeof seedRaw === 'number' && Number.isFinite(seedRaw)
        ? Math.max(-1, Math.min(2147483647, Math.floor(seedRaw)))
        : undefined;

    const payload: Record<string, unknown> = {
      model: requestedModel,
      prompt: rawPrompt,
      image: [{ image_url: resolvedImg.dataUrl }],
      size: 'auto',
      response_format: 'b64_json',
      ...(seed !== undefined ? { seed } : {}),
    };

    try {
      const upstream = await fetch('https://gen.pollinations.ai/v1/images/edits', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${apiKey}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(90_000),
      });

      if (!upstream.ok) {
        const text = (await upstream.text().catch(() => '')).slice(0, 400);
        if (upstream.status === 401 || upstream.status === 403) {
          res.status(upstream.status).json({
            error: 'Pollinations rejected the API key. Double-check POLLINATIONS_API_KEY in Settings > Secrets.',
          });
          return;
        }
        if (upstream.status === 402) {
          res.status(402).json({
            error: 'Pollinations pollen balance is too low for this model. Try FLUX.2 Klein 4B or MAI Image 2.7 Flash, or top up at enter.pollinations.ai.',
          });
          return;
        }
        if (upstream.status === 429) {
          res.status(429).json({
            error: 'Pollinations rate limit reached. Wait a few seconds and try again.',
          });
          return;
        }
        res.status(upstream.status >= 400 && upstream.status < 600 ? upstream.status : 502).json({
          error: text ? `Pollinations error (${upstream.status}): ${text}` : `Pollinations returned HTTP ${upstream.status}.`,
        });
        return;
      }

      const json = (await upstream.json()) as {
        data?: Array<{ b64_json?: string; url?: string }>;
        b64_json?: string;
        url?: string;
      };
      const first = Array.isArray(json.data) && json.data[0] ? json.data[0] : json;

      if (typeof first.b64_json === 'string' && first.b64_json.trim()) {
        const cleanB64 = first.b64_json.replace(/^data:image\/[a-zA-Z0-9+.-]+;base64,/, '').replace(/\s+/g, '');
        const bytes = Buffer.from(cleanB64, 'base64');
        const mimeType = sniffImageMime(bytes);
        res.json({
          mimeType,
          dataUrl: `data:${mimeType};base64,${bytes.toString('base64')}`,
          model: requestedModel,
        });
        return;
      }

      if (typeof first.url === 'string' && first.url.trim()) {
        let parsedUrl: URL;
        try {
          parsedUrl = new URL(first.url.trim());
        } catch {
          res.status(502).json({ error: 'Pollinations returned an invalid image URL.' });
          return;
        }
        if (parsedUrl.protocol !== 'https:' || !ALLOWED_POLLINATIONS_MEDIA_HOSTS.has(parsedUrl.hostname)) {
          res.status(502).json({ error: 'Pollinations returned an unexpected image host.' });
          return;
        }
        const imgRes = await fetch(parsedUrl.toString(), {
          signal: AbortSignal.timeout(45_000),
        });
        if (!imgRes.ok) {
          res.status(502).json({ error: `Could not download generated image (HTTP ${imgRes.status}).` });
          return;
        }
        const bytes = Buffer.from(await imgRes.arrayBuffer());
        const mimeType = sniffImageMime(bytes);
        res.json({
          mimeType,
          dataUrl: `data:${mimeType};base64,${bytes.toString('base64')}`,
          model: requestedModel,
        });
        return;
      }

      res.status(502).json({ error: 'Pollinations returned no image data. Please try again.' });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unexpected Pollinations error.';
      console.error('[/api/ai/pollinations-edit] error:', msg);
      const isTimeout = msg.toLowerCase().includes('timeout') || msg.toLowerCase().includes('abort');
      res.status(isTimeout ? 504 : 502).json({
        error: isTimeout
          ? 'Pollinations took too long to respond. Try again or pick a faster model.'
          : 'Could not reach Pollinations image editing service.',
      });
    }
  });

  if (!isProduction) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.resolve(__dirname, 'dist');
    if (fs.existsSync(distPath)) {
      app.use(express.static(distPath));
      app.get('*', (_req, res) => {
        res.sendFile(path.join(distPath, 'index.html'));
      });
    }
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`FrameStage server listening on http://localhost:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
