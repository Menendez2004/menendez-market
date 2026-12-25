import { expect, mock, test } from 'claude-code/testing'

const CORNER = {
  component: 'AbovePrompt',
  props: { hasSurvey: false, isWorking: false, maxRows: 10, bodyColumns: 80 },
} as const

const start = async ($: any, on: any) => {
  on('command.register', () => ({ value: { command: 'pet' } }))
  on('prompt.edit', (_$: unknown, e: { text: string; inputText: string }) => ({
    text: e.text + e.inputText,
    cursor: e.text.length + e.inputText.length,
  }))
  on('session.start', (_$: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('turn.start', () => ({ turnId: 't1' }))
  on('classic.UserPromptSubmit', () => ({}))
  on('prompt.attachment', (_$: unknown, e: { text: string }) => ({ text: e.text }))
  on('classic.PostToolUse', () => ({}))
  on('classic.PostToolUseFailure', () => ({}))
  await $.session.start({ cwd: '/tmp', surface: 'terminal', isInteractive: true })
}

const texts = async (ui: { find: (q: { type: 'Text'; text: RegExp }) => Promise<unknown> }, text: RegExp) =>
  ui.find({ type: 'Text', text })

test('Clawd is awake with the laptop behind its back, then sleeps with Zzz when idle', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface, ...CORNER } as never)
    expect(await texts(ui as never, /hi!/)).toBeDefined()
    expect(await texts(ui as never, /█▀█▀█▀█/)).toBeDefined()
    expect(await texts(ui as never, /▐/)).toBeDefined()
    expect(await texts(ui as never, /╲/)).toBeUndefined()
    await ui.unmount()
  }

  await clock.advance(61_000)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface, ...CORNER } as never)
    expect(await texts(ui as never, /Zzz/)).toBeDefined()
    await ui.unmount()
  }
})

test('asleep, Clawd lies still while Zs float up out of its head', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await clock.advance(61_000)

  const bodies = new Set<string>()
  const zFrames = new Set<string>()
  for (let i = 0; i < 16; i++) {
    await clock.advance(250)
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const head = (await ui.find({ type: 'Text', text: /▄▄▄▄▄▄▄/ } as never)) as { text?: string } | undefined
    const legs = (await ui.find({ type: 'Text', text: /█▀█▀█▀█/ } as never)) as { text?: string } | undefined
    const z = (await ui.find({ type: 'Text', text: /^[·zZ]$/ } as never)) as { text?: string } | undefined
    bodies.add(`${head?.text}|${legs?.text}`)
    expect(z).toBeDefined()
    zFrames.add(String(z?.text))
    await ui.unmount()
  }
  // One body shape the whole time; the Zs change.
  expect(bodies.size).toBe(1)
  expect(zFrames.size).toBeGreaterThan(1)
})

test('typing in the prompt wakes Clawd up', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await clock.advance(61_000)

  await ($.prompt as any).edit({ origin: 'composer', text: '', cursor: 0, start: 0, end: 0, inputText: 'h' } as never)
  await clock.advance(1_000)

  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  expect(await texts(ui as never, /Zzz/)).toBeUndefined()
  expect(await texts(ui as never, /hi!/)).toBeDefined()
  await ui.unmount()
})

test('when work starts Clawd turns sideways, pulls out the laptop and types', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await ($.turn as any).start({ text: 'hello' })

  const look = async (pattern: RegExp) => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, pattern)
    await ui.unmount()
    return found
  }

  // Facing you, the body has a full row of eyes and arms; in profile the
  // eyes sit toward the front and the back arm is gone.
  const facing = /^███$/
  const sideways = /^██ $/

  await clock.advance(500)
  expect(await look(/hmm…/)).toBeDefined()
  expect(await look(sideways)).toBeDefined()
  expect(await look(facing)).toBeUndefined()

  await clock.advance(500)
  expect(await look(/got it!/)).toBeDefined()
  expect(await look(/^▄▄▄$/)).toBeDefined()

  await clock.advance(500)
  expect(await look(/^▀▀▀$/)).toBeDefined()

  await clock.advance(500)
  expect(await look(/╲/)).toBeDefined()
  expect(await look(/^▀▀▀$/)).toBeDefined()
  expect(await look(/✻/)).toBeDefined()

  // Typing shows no words: the front arm goes down onto the keys and back
  // up, and the sparks keep popping.
  const armDown = /^▀█▀█▀█▀█ $/
  const beats = new Set<boolean>()
  for (let i = 0; i < 4; i++) {
    await clock.advance(250)
    expect(await look(/tap/)).toBeUndefined()
    expect(await look(/✻/)).toBeDefined()
    expect(await look(sideways)).toBeDefined()
    beats.add(Boolean(await look(armDown)))
  }
  expect([...beats].sort()).toEqual([false, true])

  await ($.turn as any).complete({}).catch(() => undefined)
  await clock.advance(500)
  expect(await look(/done!/)).toBeDefined()

  await clock.advance(2_000)
  expect(await look(/hi!/)).toBeDefined()
  expect(await look(facing)).toBeDefined()
  expect(await look(/╲/)).toBeUndefined()
  expect(await look(/^▀▀▀$/)).toBeUndefined()
  expect(await look(/^▄▄▄$/)).toBeUndefined()
})

// What the engine injects into a request: a plan-mode reminder or the note
// that plan mode has ended.
const planNote = ($: any, type: 'plan_mode' | 'plan_mode_exit', agentId?: string) =>
  $.prompt.attachment({
    type,
    text: type === 'plan_mode' ? 'Plan mode is active.' : 'You have exited plan mode.',
    origin: { kind: 'engine' },
    ...(agentId === undefined ? {} : { agentId }),
    detail:
      type === 'plan_mode'
        ? { reminder: 'full', planFilePath: '/tmp/plan.md', hasPlan: false }
        : { planFilePath: '/tmp/plan.md', hasPlan: false },
  })

test('in plan mode Clawd wears a hard hat and marches instead of opening the laptop', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await ($.turn as any).start({ text: 'plan the refactor' })
  await planNote($, 'plan_mode')

  const look = async (pattern: RegExp) => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, pattern)
    await ui.unmount()
    return found
  }

  await clock.advance(3_000)
  expect(await look(/planning/)).toBeDefined()
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeDefined() // the brim
  expect(await look(/╲/)).toBeUndefined() // no laptop out

  // Marching: the legs change stance.
  const stances = new Set<boolean>()
  for (let i = 0; i < 4; i++) {
    await clock.advance(250)
    stances.add(Boolean(await look(/^ ▀█▀█▀█▀ $/)))
  }
  expect([...stances].sort()).toEqual([false, true])

  // A stale permission_mode on a settings-hook event does not take the hat off.
  await ($.classic as any).UserPromptSubmit({ prompt: 'go on', permission_mode: 'default' })
  await clock.advance(500)
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeDefined()

  // The engine's note that plan mode ended does: the laptop comes out again.
  await planNote($, 'plan_mode_exit')
  await clock.advance(3_000)
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeUndefined()
  expect(await look(/╲/)).toBeDefined()
})

test('plan mode from a settings-hook event puts the hat on too', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await ($.classic as any).UserPromptSubmit({ prompt: 'plan it', permission_mode: 'plan' })
  await clock.advance(500)
  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  expect(await texts(ui as never, /^▀▀▀▀▀▀▀$/)).toBeDefined()
  await ui.unmount()
})

// Draws the footer under the prompt with this hint, as the engine does on
// every change. Nothing beneath the plugins draws it in a test, so the mount
// itself rejects once the plugin has read the line.
const showFooter = ($: any, hint: string) =>
  $.ui
    .mount({
      plugin: 'clawd-pet',
      surface: 'terminal',
      component: 'PromptHint',
      props: { isDraft: false, isWorking: false, hint },
    })
    .then((ui: { unmount: () => Promise<void> }) => ui.unmount(), () => undefined)

test('Shift+Tab into plan mode puts the hat on at once, and out of it takes it off', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  const hasHat = async () => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const brim = await texts(ui as never, /^▀▀▀▀▀▀▀$/)
    await ui.unmount()
    return brim !== undefined
  }

  // A footer that says nothing of plan mode changes nothing.
  await showFooter($, '? for shortcuts')
  await clock.advance(500)
  expect(await hasHat()).toBe(false)

  // No prompt sent: the footer alone puts the hat on...
  await showFooter($, '⏸ plan mode on (shift+tab to cycle)')
  await clock.advance(500)
  expect(await hasHat()).toBe(true)

  // ...and takes it off when Shift+Tab moves on.
  await showFooter($, '⏵⏵ accept edits on (shift+tab to cycle)')
  await clock.advance(500)
  expect(await hasHat()).toBe(false)
})

test('Claude plans with its Plan subagent: hard hat on while it runs', async ($, on) => {
  const clock = mock.clock(on)
  // The Plan agent takes two seconds to answer.
  on('tool.call', async () => {
    await clock.sleep(2_000)
    return { result: { status: 'completed' }, text: 'the plan' }
  })
  await start($, on)
  await ($.turn as any).start({ text: 'plan how to add dark mode' })

  const look = async (pattern: RegExp) => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, pattern)
    await ui.unmount()
    return found
  }

  const call = ($.tool as any).call({
    tool: 'Agent',
    description: 'Plan dark mode',
    prompt: 'Plan how to add dark mode',
    subagent_type: 'Plan',
  })
  await clock.advance(750)
  expect(await look(/planning/)).toBeDefined()
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeDefined()

  await clock.advance(1_500)
  await call
  await clock.advance(500)
  expect(await look(/planning/)).toBeUndefined()
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeUndefined()
})

test("a subagent's plan-mode reminder does not put the hat on", async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await planNote($, 'plan_mode', 'agent-1')
  await clock.advance(500)
  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  expect(await texts(ui as never, /^▀▀▀▀▀▀▀$/)).toBeUndefined()
  await ui.unmount()
})

test('a failing command knocks Clawd out for a few seconds', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)

  const look = async (pattern: RegExp) => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, pattern)
    await ui.unmount()
    return found
  }

  await ($.classic as any).PostToolUseFailure({
    tool_name: 'Bash',
    tool_input: { command: 'npm test' },
    tool_use_id: 'toolu_1',
    error: 'Exit code 1',
  })
  expect(await look(/oops!/)).toBeDefined()
  expect(await look(/×/)).toBeDefined()

  await clock.advance(3_500)
  expect(await look(/oops!/)).toBeUndefined()
  expect(await look(/hi!/)).toBeDefined()

  // A failed edit is no code error, and an interrupt is not either.
  await ($.classic as any).PostToolUseFailure({ tool_name: 'Edit', tool_input: {}, tool_use_id: 'toolu_2', error: 'no match' })
  await ($.classic as any).PostToolUseFailure({
    tool_name: 'Bash',
    tool_input: {},
    tool_use_id: 'toolu_3',
    error: 'interrupted',
    is_interrupt: true,
  })
  expect(await look(/oops!/)).toBeUndefined()
})

test('fits in three rows when the band has no fourth', async ($, on) => {
  mock.clock(on)
  await start($, on)

  const ui = await $.ui.mount({
    plugin: 'clawd-pet',
    surface: 'terminal',
    component: 'AbovePrompt',
    props: { ...CORNER.props, maxRows: 3 },
  } as never)
  expect(await texts(ui as never, /hi!/)).toBeDefined()
  expect(await texts(ui as never, /█▀█▀█▀█/)).toBeDefined()
  await ui.unmount()
})

test('gives the band back to a survey', async ($, on) => {
  mock.clock(on)
  await start($, on)

  // The pet passes, so the drawing falls to what is beneath it: in a test,
  // nothing, which the mount reports instead of drawing Clawd.
  const error = await $.ui
    .mount({
      plugin: 'clawd-pet',
      surface: 'terminal',
      component: 'AbovePrompt',
      props: { ...CORNER.props, hasSurvey: true },
    } as never)
    .then(() => undefined, (err: Error) => err)
  expect(String(error)).toContain('no implementation for ui.render')
})

// The color Clawd's body is drawn in: the legs row's color.
const bodyColor = async ($: any) => {
  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER })
  // Each row is an outer Text holding one Text per colored run.
  const legs = (await ui.find({ type: 'Text', text: /█▀█▀█▀█/ })) as
    | { children?: Array<{ props?: { color?: string } }> }
    | undefined
  await ui.unmount()
  return legs?.children?.[0]?.props?.color
}

test('Clawd is orange by default', async ($, on) => {
  mock.clock(on)
  await start($, on)
  expect(await bodyColor($)).toBe('#E8713A')
})

test('the color picked in /config paints Clawd', { options: { color: 'blue' } }, async ($, on) => {
  mock.clock(on)
  await start($, on)
  expect(await bodyColor($)).toBe('#4A90E2')
})

test('a custom hex in /config wins over the picked color', { options: { color: 'blue', customColor: '#00BCD4' } }, async ($, on) => {
  mock.clock(on)
  await start($, on)
  expect(await bodyColor($)).toBe('#00bcd4') // stored lowercase
})

test('a malformed custom hex is ignored', { options: { color: 'green', customColor: 'not a color' } }, async ($, on) => {
  mock.clock(on)
  await start($, on)
  expect(await bodyColor($)).toBe('#4CAF50')
})

test('/pet color repaints Clawd now and saves the choice', async ($, on) => {
  mock.clock(on)
  const saved: Array<{ key: string; value: unknown }> = []
  on('config.set', (_$, e) => {
    saved.push({ key: e.key, value: e.value })
    return { value: e.value }
  })
  await start($, on)
  const pet = (args: string) =>
    ($.command as any).run({ command: 'pet', args, origin: { kind: 'composer' }, presentation: {} }) as Promise<{ text?: string }>

  // A palette name: saved as the pick, the custom hex cleared.
  expect((await pet('color green')).text).toContain('green')
  expect(await bodyColor($)).toBe('#4CAF50')
  expect(saved).toEqual([
    { key: 'clawd-pet.color', value: 'green' },
    { key: 'clawd-pet.customColor', value: '' },
  ])

  // A hex of the person's own, short form included: saved as the custom hex.
  saved.length = 0
  expect((await pet('color #0bc')).text).toContain('#00bbcc')
  expect(await bodyColor($)).toBe('#00bbcc')
  expect(saved).toEqual([{ key: 'clawd-pet.customColor', value: '#00bbcc' }])

  // Something else: an explanation, nothing changed or saved.
  saved.length = 0
  expect((await pet('color sparkly')).text).toContain('not a color')
  expect(await bodyColor($)).toBe('#00bbcc')
  expect(saved).toEqual([])

  // With no color, the list of colors.
  expect((await pet('color')).text).toContain('orange, blue')
})

// A subagent's turn ending, as the engine reports it.
const finish = ($: any, agentId: string) =>
  $.turn.complete({ answer: 'done', durationMs: 1, isAborted: false, turnId: `turn-${agentId}`, agentId, reason: 'answer' })

const answerTurns = (on: any) => on('turn.complete', (_$: unknown, e: { answer: string }) => ({ text: e.answer }))

test('each subagent brings its own helper: glasses to research, hard hat to plan, laptop to code', async ($, on) => {
  const clock = mock.clock(on)
  const ids = ['r1', 'p1', 'c1']
  on('agent.spawn', () => ({ model: 'm', agentId: ids.shift() }))
  on('classic.SubagentStop', () => ({}))
  answerTurns(on)
  await start($, on)

  const look = async (pattern: RegExp) => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, pattern)
    await ui.unmount()
    return found
  }

  // Alone, no glasses, no hat, no laptop open.
  expect(await look(/^▄▀▀▀▀▀▄$/)).toBeUndefined()

  await ($.agent as any).spawn({ prompt: 'look around', subagentType: 'Explore' })
  await clock.advance(250)
  expect(await look(/^▄▀▀▀▀▀▄$/)).toBeDefined() // the researcher, in its round glasses
  expect(await look(/^ +\? +$/)).toBeDefined() // wondering
  expect(await look(/^▀▀▀▀▀▀▀$/)).toBeUndefined()

  await ($.agent as any).spawn({ prompt: 'plan it', subagentType: 'Plan' })
  await clock.advance(250)
  expect(await look(/^▄▄$/)).toBeDefined() // the planner's hard hat
  // Clawd itself is idle: it still says hi.
  expect(await look(/hi!/)).toBeDefined()

  await ($.agent as any).spawn({ prompt: 'write it', subagentType: 'general-purpose' })
  await clock.advance(250)
  expect(await look(/╲/)).toBeDefined() // the coder's open laptop
  // The coder taps the keys: its arm drops level with the keyboard and back
  // up, never down to the floor by its legs.
  const strokes = new Set<string>()
  for (let i = 0; i < 4; i++) {
    await clock.advance(250)
    if (await look(/^▀█▀█▀█ $/)) strokes.add('down')
    if (await look(/^ █▀█▀█ $/)) strokes.add('up')
    expect(await look(/^▄█▀█▀█ $/)).toBeUndefined()
  }
  expect([...strokes].sort()).toEqual(['down', 'up'])

  // When a subagent finishes, its helper leaves.
  await finish($, 'r1')
  await clock.advance(250)
  expect(await look(/^▄▀▀▀▀▀▄$/)).toBeUndefined()
  expect(await look(/^▄▄$/)).toBeDefined()

  await ($.classic as any).SubagentStop({ agent_id: 'p1', agent_type: 'Plan', stop_hook_active: false, agent_transcript_path: '/tmp/t' })
  await clock.advance(250)
  expect(await look(/^▄▄$/)).toBeUndefined()
  expect(await look(/╲/)).toBeDefined()

  await finish($, 'c1')
  await clock.advance(250)
  expect(await look(/╲/)).toBeUndefined()
})

test("a subagent's turn ending does not end Clawd's own work", async ($, on) => {
  const clock = mock.clock(on)
  on('agent.spawn', () => ({ model: 'm', agentId: 'c1' }))
  answerTurns(on)
  await start($, on)
  await ($.turn as any).start({ text: 'build it' })
  await ($.agent as any).spawn({ prompt: 'write it', subagentType: 'general-purpose' })
  await finish($, 'c1')
  await clock.advance(2_500)
  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  expect(await texts(ui as never, /done!|hi!/)).toBeUndefined()
  await ui.unmount()
})

test("helpers are smaller, in Clawd's color, with their own hat and laptop colors; extras show as +N", async ($, on) => {
  const clock = mock.clock(on)
  let n = 0
  on('agent.spawn', () => ({ model: 'm', agentId: `a${++n}` }))
  answerTurns(on)
  await start($, on)
  const spawnAll = async (subagentType: string, count: number) => {
    for (let i = 0; i < count; i++) {
      await ($.agent as any).spawn({ prompt: 'go', subagentType })
    }
  }
  await spawnAll('Explore', 1)
  await spawnAll('Plan', 1)
  await spawnAll('general-purpose', 3)
  await clock.advance(250)

  type Node = { text?: string; props?: { color?: string; backgroundColor?: string } }
  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  const find = async (text: RegExp) => (await ui.find({ type: 'Text', text } as never)) as Node | undefined

  // At most three helpers stand next to Clawd; two more wait off to the side.
  expect(await find(/^\+2$/)).toBeDefined()
  // Smaller: a seven-pixel body with legs one row, not Clawd's nine.
  expect(await find(/^ █▀█▀█ $/)).toBeDefined()
  // Same body color as Clawd: the glasses sit on it.
  // The researcher's round glasses: blue rims around white lenses, a black
  // pupil in each, on Clawd's body color.
  const cells = ((await (ui as any).findAll({ type: 'Text' })) as Node[]).map(n => n.props ?? {})
  const has = (color: string, backgroundColor: string) =>
    cells.some(p => (p.color === color && p.backgroundColor === backgroundColor) || (p.color === backgroundColor && p.backgroundColor === color))
  expect(has('#3B7DDD', '#EAF4FF')).toBe(true) // rim on lens
  expect(has('#3B7DDD', '#000000')).toBe(true) // rim on pupil
  expect(has('#E8713A', '#3B7DDD')).toBe(true) // the rims on its head
  // Only the gear changes color: a blue hard hat, a teal laptop.
  expect((await find(/^▄▄$/))?.props?.color).toBe('#3D8BFD')
  expect((await find(/^▀▀$/))?.props?.color).toBe('#2BB3A3')
  await ui.unmount()
})

// A later session.start (an enable) must replace the animation timer, not
// stack another: the laptop still takes as long to come out.
test('a repeated session.start keeps a single animation timer', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  await $.session.start({ cwd: '/tmp', surface: 'terminal', isInteractive: true })
  await $.session.start({ cwd: '/tmp', surface: 'terminal', isInteractive: true })
  await ($.turn as any).start({ text: 'hello' })

  const isOpen = async () => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, /╲/)
    await ui.unmount()
    return found !== undefined
  }
  await clock.advance(1_000)
  expect(await isOpen()).toBe(false)
  await clock.advance(1_000)
  expect(await isOpen()).toBe(true)
})

// A subagent that never reported its end leaves with the session (/clear).
test('helpers leave when the session ends', async ($, on) => {
  const clock = mock.clock(on)
  on('agent.spawn', () => ({ model: 'm', agentId: 'lost' }))
  on('session.end', () => ({ sessionId: 's1' }))
  answerTurns(on)
  await start($, on)
  await ($.agent as any).spawn({ prompt: 'go', subagentType: 'general-purpose' })
  await clock.advance(250)

  const helperShown = async () => {
    const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
    const found = await texts(ui as never, /^▀▀$/)
    await ui.unmount()
    return found !== undefined
  }
  expect(await helperShown()).toBe(true)
  await ($.session as any).end({ reason: 'clear' })
  await clock.advance(250)
  expect(await helperShown()).toBe(false)
})

// Hidden, the timer skips its ticks; shown again, the first tick catches up.
test('a hidden Clawd skips its ticks and catches up when shown again', async ($, on) => {
  const clock = mock.clock(on)
  await start($, on)
  const pet = (args: string) =>
    ($.command as any).run({ command: 'pet', args, origin: { kind: 'composer' }, presentation: {} }) as Promise<{ text?: string }>

  expect((await pet('')).text).toContain('went home')
  await clock.advance(61_000)
  expect((await pet('')).text).toContain('is back')
  await clock.advance(250)

  const ui = await $.ui.mount({ plugin: 'clawd-pet', surface: 'terminal', ...CORNER } as never)
  expect(await texts(ui as never, /Zzz/)).toBeDefined()
  await ui.unmount()
})
