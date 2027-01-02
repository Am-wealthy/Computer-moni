import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PRESERVATION_LOCK_SUFFIX,
  buildPipelineGeminiBrief,
  buildPreservationEditPrompt,
  buildProjectFromBuilder,
  buildRecipeJsonPayload,
  countPastedStages,
  formatStagePromptForCopy,
  getEffectiveStagePrompt,
  getImageExtFromDataUrl,
  getStageDownloadFilename,
  resolveFallbackImageForStage,
} from './builderHelpers';
import {
  buildFallbackRecipeScript,
  buildStagePrompts,
  drawUniqueRecipe,
} from '../data/designEngine';

test('formatStagePromptForCopy combines positive and Avoid lines', () => {
  const recipe = drawUniqueRecipe('room-1');
  const stages = buildStagePrompts(recipe);
  const formatted = formatStagePromptForCopy(stages[0]);
  assert.ok(formatted.includes(stages[0].positive));
  assert.ok(formatted.includes(`\nAvoid: ${stages[0].negative}`));
});

test('countPastedStages counts only non-empty pasted image strings', () => {
  assert.equal(countPastedStages({}), 0);
  assert.equal(
    countPastedStages({ 0: 'data:image/png;base64,abc', 2: '', 7: 'data:image/jpeg;base64,xyz' }),
    2
  );
});

test('getImageExtFromDataUrl and getStageDownloadFilename handle common formats', () => {
  assert.equal(getImageExtFromDataUrl('data:image/png;base64,aaa'), 'png');
  assert.equal(getImageExtFromDataUrl('data:image/jpeg;base64,aaa'), 'jpg');
  assert.equal(getImageExtFromDataUrl('data:image/webp;base64,aaa'), 'webp');
  assert.equal(getStageDownloadFilename(3, 'data:image/jpeg;base64,aaa'), 'stage_3.jpg');
  assert.equal(getStageDownloadFilename(0), 'stage_0.png');
});

test('resolveFallbackImageForStage cascades from most recent pasted image down to base photo', () => {
  const pasted = { 0: 'img-0', 2: 'img-2' };
  assert.equal(resolveFallbackImageForStage(0, pasted, 'base'), 'img-0');
  assert.equal(resolveFallbackImageForStage(1, pasted, 'base'), 'img-0');
  assert.equal(resolveFallbackImageForStage(3, pasted, 'base'), 'img-2');
  assert.equal(resolveFallbackImageForStage(0, {}, 'base'), 'base');
});

test('buildProjectFromBuilder creates 8 sequential scenes matching recipe narration and images', () => {
  const recipe = drawUniqueRecipe('room-2');
  const stages = buildStagePrompts(recipe);
  const script = buildFallbackRecipeScript(recipe);
  const pasted = {
    0: 'data:image/png;base64,stage0',
    7: 'data:image/png;base64,stage7',
  };
  const proj = buildProjectFromBuilder(recipe, stages, script, pasted, '2027-01-01T00:00:00.000Z');
  assert.equal(proj.scenes.length, 8);
  assert.equal(proj.scenes[0].isBase, true);
  assert.equal(proj.scenes[0].imageUrl, 'data:image/png;base64,stage0');
  assert.equal(proj.scenes[3].imageUrl, 'data:image/png;base64,stage0');
  assert.equal(proj.scenes[7].isFinal, true);
  assert.equal(proj.scenes[7].imageUrl, 'data:image/png;base64,stage7');
  assert.equal(proj.scenes[0].introLine, script.stage_0);
  assert.equal(proj.scenes[7].introLine, script.stage_7);
  assert.equal(proj.updatedAt, '2027-01-01T00:00:00.000Z');
});

test('buildRecipeJsonPayload and buildPipelineGeminiBrief include all 8 stages', () => {
  const recipe = drawUniqueRecipe('room-1');
  const stages = buildStagePrompts(recipe);
  const script = buildFallbackRecipeScript(recipe);
  const payload = buildRecipeJsonPayload(recipe, stages, script);
  assert.equal(payload.recipe_code, recipe.recipeCode);
  assert.equal(payload.stages.length, 8);
  assert.equal(payload.narration.stage_7, script.stage_7);

  const brief = buildPipelineGeminiBrief(recipe, stages, script, 'base_room.jpeg');
  assert.ok(brief.includes('INSTRUCTIONS FOR GEMINI'));
  assert.ok(brief.includes('base_room.jpeg'));
  assert.ok(brief.includes('STAGE 0/7'));
  assert.ok(brief.includes('STAGE 7/7'));
});

test('getEffectiveStagePrompt uses trimmed override when present and falls back otherwise', () => {
  const recipe = drawUniqueRecipe('room-1');
  const stages = buildStagePrompts(recipe);
  assert.equal(getEffectiveStagePrompt(stages[0]), formatStagePromptForCopy(stages[0]));
  assert.equal(
    getEffectiveStagePrompt(stages[0], { 0: '   ' }),
    formatStagePromptForCopy(stages[0])
  );
  assert.equal(
    getEffectiveStagePrompt(stages[0], { 0: '  Add a warm brass floor lamp beside the sofa  ' }),
    'Add a warm brass floor lamp beside the sofa'
  );
});

test('buildPreservationEditPrompt appends lock sentence once when absent', () => {
  assert.equal(buildPreservationEditPrompt('   '), '');
  const added = buildPreservationEditPrompt('Add a jute area rug');
  assert.equal(added, `Add a jute area rug. ${PRESERVATION_LOCK_SUFFIX}`);
  const alreadyLocked = 'Add a mirror and keep everything else completely unchanged.';
  assert.equal(buildPreservationEditPrompt(alreadyLocked), alreadyLocked);
});

test('buildProjectFromBuilder prefers customBaseImage when no stage image is set', () => {
  const recipe = drawUniqueRecipe('room-1');
  const stages = buildStagePrompts(recipe);
  const script = buildFallbackRecipeScript(recipe);
  const custom = 'data:image/jpeg;base64,myroom';
  const proj = buildProjectFromBuilder(recipe, stages, script, {}, '2027-01-01T00:00:00.000Z', custom);
  assert.equal(proj.scenes[0].imageUrl, custom);
  assert.equal(proj.scenes[7].imageUrl, custom);
});
