// A test-only Cordis tool. Keep a real call open until the harness has shown Working.
export const inject = ['tools']
export function apply(ctx, { port }) {
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('missing test port')
  ctx.tools.register({
    name: 'fixture_pause', description: 'Wait for the local UI test',
    parameters: { type: 'object', properties: {} }, validate: () => [],
    output: { schema: { type: 'string' }, render: (_, text) => [{ type: 'text', text }] },
    async execute() { return (await fetch(`http://127.0.0.1:${port}/hold`)).text() },
  })
}
