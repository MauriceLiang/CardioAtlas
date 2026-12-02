import type cytoscape from 'cytoscape'
import type { GraphNode } from '../../api/graph'

export interface GraphPalette {
  text: string
  textMuted: string
  canvas: string
  edge: string
  accent: string
  focus: string
  kinds: Record<GraphNode['kind'], string>
}

export function kindFill(kind: GraphNode['kind'], palette: GraphPalette): string {
  return palette.kinds[kind] || palette.textMuted
}

export function buildGraphStyle(palette: GraphPalette): cytoscape.StylesheetStyle[] {
  return [
    {
      selector: 'node',
      style: {
        shape: 'ellipse',
        width: 'data(diameter)',
        height: 'data(diameter)',
        'background-color': 'data(fill)',
        'border-width': 0,
        label: 'data(label)',
        'text-valign': 'bottom',
        'text-halign': 'center',
        'text-margin-y': 6,
        'font-size': 12,
        'text-wrap': 'wrap',
        'text-max-width': '116px',
        color: palette.text,
        'min-zoomed-font-size': '10',
        'transition-property': 'opacity, border-width',
        'transition-duration': 120,
      },
    },
    {
      selector: 'node.label-priority',
      style: { 'min-zoomed-font-size': '6' },
    },
    {
      selector: 'node.label-always',
      style: { 'min-zoomed-font-size': '0', 'font-size': 13, 'font-weight': 600 },
    },
    {
      selector: 'node.is-selected',
      style: { 'border-width': 2, 'border-color': palette.accent },
    },
    {
      selector: 'node.is-hovered',
      style: { 'border-width': 2, 'border-color': palette.text },
    },
    {
      selector: 'edge',
      style: {
        width: 0.9,
        opacity: 0.55,
        'line-color': palette.edge,
        'target-arrow-color': palette.edge,
        'target-arrow-shape': 'triangle',
        'arrow-scale': 0.55,
        'curve-style': 'bezier',
        'transition-property': 'opacity, width',
        'transition-duration': 120,
      },
    },
    {
      selector: 'edge.is-path',
      style: { opacity: 0.8, 'arrow-scale': 0.8 },
    },
    {
      selector: 'edge.is-leaf',
      style: { width: 1.15, opacity: 0.78 },
    },
    {
      selector: 'edge.is-selected, edge.is-hovered',
      style: {
        width: 1.9,
        opacity: 1,
        label: 'data(label)',
        'font-size': 10,
        color: palette.text,
        'text-background-color': palette.canvas,
        'text-background-opacity': 0.94,
        'text-background-padding': '4px',
        'text-rotation': 'autorotate',
        'arrow-scale': 0.9,
      },
    },
    {
      selector: '.is-dimmed',
      style: { opacity: 0.16 },
    },
    {
      selector: 'node.is-dimmed',
      style: { 'text-opacity': 0.2 },
    },
    {
      selector: 'node:active',
      style: { 'overlay-opacity': 0, 'overlay-padding': 0, 'overlay-color': 'transparent' },
    },
    {
      selector: 'edge:active',
      style: { 'overlay-opacity': 0, 'overlay-padding': 0, 'overlay-color': 'transparent' },
    },
    {
      selector: 'node.label-hidden',
      style: { 'text-opacity': 0 },
    },
    {
      selector: 'node:focus-visible',
      style: { 'border-width': 2, 'border-color': palette.focus },
    },
  ]
}
