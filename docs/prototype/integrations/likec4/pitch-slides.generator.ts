// pitch-anything slide export for LikeC4 · add to your LikeC4 project's likec4.config.ts
//
//   import { defineConfig } from 'likec4/config'
//   import { pitchSlides } from './pitch-slides.generator'
//   export default defineConfig({ name: 'my-architecture', generators: { 'pitch-slides': pitchSlides } })
//
//   npx likec4 gen pitch-slides        → slides/likec4-slides.json
//
// It writes every view whose id starts with slide_ (views made for slides, 4 to 8 boxes) in the small,
// stable shape scripts/likec4.py reads: layout positions, titles, kinds, tags, metadata and links.
// Point a c4 slide at the file: model: {likec4: ../architecture/slides/likec4-slides.json, view: slide_exec_context}
//
// The property names of layouted views differ between LikeC4 versions. Every read below is defensive,
// and `npx likec4 gen pitch-slides` followed by `python scripts/likec4.py views slides/likec4-slides.json`
// shows at once whether nodes, positions and edges came through. Pin the likec4 version you tested with.

const txt = (v: any): string => (typeof v === 'string' ? v : v?.txt ?? v?.md ?? '') || ''

export const pitchSlides = async ({ likec4model, ctx }: any) => {
  const views: Record<string, any> = {}
  const elements: Record<string, any> = {}
  for (const el of likec4model.elements()) {
    const meta = typeof el.getMetadata === 'function' ? el.getMetadata() : el.$element?.metadata
    elements[el.id] = {
      id: el.id, kind: el.kind, title: el.title, technology: el.technology ?? '',
      description: txt(el.description), tags: [...(el.tags ?? [])],
      metadata: meta ?? {}, links: (el.links ?? []).map((l: any) => ({ url: l.url, title: l.title ?? '' })),
    }
  }
  for (const vm of likec4model.views()) {
    if (!String(vm.id).startsWith('slide_')) continue
    const v: any = vm.$layouted ?? vm.$view ?? vm
    views[vm.id] = {
      id: vm.id,
      title: vm.title ?? v.title ?? '',
      viewOf: v.viewOf ?? null,
      dynamic: (v._type ?? v.__) === 'dynamic',
      nodes: (v.nodes ?? []).map((n: any) => ({
        id: n.id, kind: n.kind, title: n.title, technology: n.technology ?? '', description: txt(n.description),
        tags: [...(n.tags ?? [])], parent: n.parent ?? null, children: [...(n.children ?? [])],
        position: n.position ?? [n.x ?? 0, n.y ?? 0], width: n.width ?? 0, height: n.height ?? 0,
        color: n.color ?? null,
      })),
      edges: (v.edges ?? []).map((e: any) => ({
        id: e.id, source: e.source, target: e.target, label: txt(e.label), technology: e.technology ?? '',
        tags: [...(e.tags ?? [])], line: e.line ?? e.style?.line ?? null,
      })),
    }
  }
  await ctx.write({
    path: 'slides/likec4-slides.json',
    content: JSON.stringify({ generator: 'pitch-slides/1', generatedAt: new Date().toISOString(), elements, views }, null, 2),
  })
}
