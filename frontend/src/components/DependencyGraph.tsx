import dagre from "@dagrejs/dagre";
import { useMemo } from "react";
import {
    ReactFlow,
    Background,
    Controls,
    MiniMap,
    MarkerType,
    type Node,
    type Edge,
} from "@xyflow/react";

import type { DependencyNode } from "../services/api";

import "@xyflow/react/dist/style.css";

import type { DependencyGraph as DependencyGraphData } from "../services/api";

interface Props {
    graph: DependencyGraphData;
    selectedNodeId: string | null;
    onNodeSelect: (node: DependencyNode) => void;
  }

const relationshipColors: Record<string, string> = {
    dependency: "#75AEEA",
    implements: "#83C9AD",
    extends: "#E9A987",
};


function getConnectedComponents(
    nodes: DependencyGraphData["nodes"],
    edges: DependencyGraphData["edges"]
) {
    const adjacency = new Map<string, Set<string>>();

    nodes.forEach((node) => {
        adjacency.set(node.id, new Set());
    });

    edges.forEach((edge) => {
        adjacency.get(edge.source)?.add(edge.target);
        adjacency.get(edge.target)?.add(edge.source);
    });

    const visited = new Set<string>();
    const components: string[][] = [];

    nodes.forEach((node) => {
        if (visited.has(node.id)) return;

        const component: string[] = [];
        const stack = [node.id];

        while (stack.length > 0) {
            const current = stack.pop()!;

            if (visited.has(current)) continue;

            visited.add(current);
            component.push(current);

            adjacency.get(current)?.forEach((neighbor) => {
                if (!visited.has(neighbor)) {
                    stack.push(neighbor);
                }
            });
        }

        components.push(component);
    });

    return components;
}


export default function DependencyGraph({
    graph,
    selectedNodeId,
    onNodeSelect,
}: Props) {

    const { nodes, edges } = useMemo(() => {
        const NODE_WIDTH = 210;
        const NODE_HEIGHT = 80;

        // Configure Dagre layout

        // Identify connected groups
        const components = getConnectedComponents(
            graph.nodes,
            graph.edges
        );

        const componentLayouts: {
            positions: Map<string, { x: number; y: number }>;
            width: number;
            height: number;
        }[] = [];

        // Layout each connected group independently
        components.forEach((component) => {
            const dagreGraph = new dagre.graphlib.Graph();

            dagreGraph.setDefaultEdgeLabel(() => ({}));

            dagreGraph.setGraph({
                rankdir: "LR",
                ranksep: 110,
                nodesep: 65,
                edgesep: 25,
                marginx: 30,
                marginy: 30,
            });

            component.forEach((nodeId) => {
                dagreGraph.setNode(nodeId, {
                    width: NODE_WIDTH,
                    height: NODE_HEIGHT,
                });
            });

            const componentSet = new Set(component);

            graph.edges.forEach((edge) => {
                if (
                    componentSet.has(edge.source) &&
                    componentSet.has(edge.target)
                ) {
                    dagreGraph.setEdge(edge.source, edge.target);
                }
            });

            dagre.layout(dagreGraph);

            const positions = new Map<
                string,
                { x: number; y: number }
            >();

            let minX = Infinity;
            let minY = Infinity;
            let maxX = -Infinity;
            let maxY = -Infinity;

            component.forEach((nodeId) => {
                const position = dagreGraph.node(nodeId);

                positions.set(nodeId, position);

                minX = Math.min(minX, position.x - NODE_WIDTH / 2);
                minY = Math.min(minY, position.y - NODE_HEIGHT / 2);
                maxX = Math.max(maxX, position.x + NODE_WIDTH / 2);
                maxY = Math.max(maxY, position.y + NODE_HEIGHT / 2);
            });

            componentLayouts.push({
                positions,
                width: maxX - minX,
                height: maxY - minY,
            });
        });

        // Arrange groups in two columns

        // Separate connected groups from standalone classes
        const connectedIndices = components
            .map((component, index) => ({ component, index }))
            .filter(({ component }) => component.length > 1)
            .map(({ index }) => index);

        const standaloneIndices = components
            .map((component, index) => ({ component, index }))
            .filter(({ component }) => component.length === 1)
            .map(({ index }) => index);

        const columnGap = 160;
        const rowGap = 100;

        const connectedColumnWidths = [
            Math.max(
                0,
                ...connectedIndices
                    .filter((_, i) => i % 2 === 0)
                    .map((index) => componentLayouts[index].width)
            ),
            Math.max(
                0,
                ...connectedIndices
                    .filter((_, i) => i % 2 === 1)
                    .map((index) => componentLayouts[index].width)
            ),
        ];

        const componentOffsets: { x: number; y: number }[] = [];

        // Position connected groups in two columns
        let currentY = 0;

        for (let i = 0; i < connectedIndices.length; i += 2) {
            const firstIndex = connectedIndices[i];
            const secondIndex = connectedIndices[i + 1];

            const first = componentLayouts[firstIndex];
            const second = secondIndex !== undefined
                ? componentLayouts[secondIndex]
                : undefined;

            const rowHeight = Math.max(
                first.height,
                second?.height ?? 0
            );

            componentOffsets[firstIndex] = {
                x: 0,
                y: currentY,
            };

            if (secondIndex !== undefined) {
                componentOffsets[secondIndex] = {
                    x: connectedColumnWidths[0] + columnGap,
                    y: currentY,
                };
            }

            currentY += rowHeight + rowGap;
        }

        // Place standalone classes in a compact four-column grid
        const standaloneColumns = 4;
        const standaloneGapX = 70;
        const standaloneGapY = 55;

        const standaloneStartY = currentY + 50;

        standaloneIndices.forEach((index, position) => {
            const layout = componentLayouts[index];
            const nodePosition = layout.positions.get(components[index][0])!;

            const column = position % standaloneColumns;
            const row = Math.floor(position / standaloneColumns);

            const targetX = column * (NODE_WIDTH + standaloneGapX);
            const targetY = standaloneStartY + row * (NODE_HEIGHT + standaloneGapY);

            componentOffsets[index] = {
                x: targetX - (nodePosition.x - NODE_WIDTH / 2),
                y: targetY - (nodePosition.y - NODE_HEIGHT / 2),
            };
        });


        const nodePositions = new Map<
            string,
            { x: number; y: number }
        >();

        

        componentLayouts.forEach((layout, index) => {
            const offset = componentOffsets[index];

            layout.positions.forEach((position, nodeId) => {
                nodePositions.set(nodeId, {
                    x: position.x - NODE_WIDTH / 2 + offset.x,
                    y: position.y - NODE_HEIGHT / 2 + offset.y,
                });
            });
        });

        const flowNodes: Node[] = graph.nodes.map((item) => {
            const role = item.spring_roles[0] || "Other";

            const roleColors: Record<string, string> = {
                Controller: "#75AEEA",
                Service: "#83C9AD",
                Repository: "#E9A987",
                Other: "#9CAFC2",
            };

            const isSelected = item.id === selectedNodeId;

            const position = nodePositions.get(item.id);

            return {
                id: item.id,
                position: {
                    x: position?.x ?? 0,
                    y: position?.y ?? 0,
                },
                data: {
                    label: (
                        <div style={{ textAlign: "center" }}>
                            <div style={{ fontWeight: 700 }}>
                                {item.name}
                            </div>
                            <div style={{ fontSize: 11, opacity: 0.8 }}>
                                {role}
                            </div>
                        </div>
                    ),
                },
                style: {
                    background: "#26364A",
                    color: "#E8E5DC",
                    border: isSelected
                        ? "2px solid #E8E5DC"
                        : `1px solid ${roleColors[role] ?? roleColors.Other}`,
                    borderRadius: 12,
                    padding: 14,
                    width: NODE_WIDTH,
                    height: NODE_HEIGHT,
                    fontSize: 13,
                    boxShadow: isSelected
                        ? "0 0 0 3px rgba(117,174,234,0.18)"
                        : "none",
                  },
            };
        });

        const flowEdges: Edge[] = graph.edges.map((item, index) => {
            const relationshipTypes = item.relationship_types ?? [];

            const relationship = relationshipTypes.includes("extends")
                ? "extends"
                : relationshipTypes.includes("implements")
                    ? "implements"
                    : "dependency";

            const color = relationshipColors[relationship];

            const injectionLabel = item.injection_types?.join(", ");

            const label = [
                ...relationshipTypes,
                ...(injectionLabel ? [injectionLabel] : []),
            ].join(" · ");

            return {
                id: `${item.source}-${item.target}-${index}`,
                source: item.source,
                target: item.target,
                label,
                type: "smoothstep",
                animated: relationship === "dependency",
                markerEnd: {
                    type: MarkerType.ArrowClosed,
                    color,
                },
                style: {
                    stroke: color,
                    strokeWidth: 2,
                    ...(relationship === "implements"
                        ? { strokeDasharray: "6 4" }
                        : relationship === "extends"
                            ? { strokeDasharray: "3 3" }
                            : {}),
                },
                labelStyle: {
                    fill: color,
                    fontSize: 11,
                    fontWeight: 600,
                },
                labelBgStyle: {
                    fill: "#1D2733",
                },
                labelBgPadding: [6, 4] as [number, number],
                labelBgBorderRadius: 5,
            };
        });

        return {
            nodes: flowNodes,
            edges: flowEdges,
        };
    }, [graph]);


    if (nodes.length === 0) {
        return <p>No Java classes found in this repository.</p>;
    }

    return (
        <div
            style={{
                width: "100%",
                height: 600,
                background: "#151B24",
                borderRadius: 14,
                overflow: "hidden",
                position: "relative",
            }}
        >
            {/* Relationship legend */}
            <div
                style={{
                    position: "absolute",
                    top: 14,
                    left: 14,
                    zIndex: 5,
                    background: "#1D2733",
                    border: "1px solid #344253",
                    borderRadius: 10,
                    padding: "12px 14px",
                    display: "flex",
                    flexDirection: "column",
                    gap: 9,
                    color: "#E8E5DC",
                    fontSize: 12,
                }}
            >
                <div style={{ fontWeight: 700, marginBottom: 2 }}>
                    Relationship types
                </div>

                {Object.entries(relationshipColors).map(([type, color]) => (
                    <div
                        key={type}
                        style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 9,
                        }}
                    >
                        <div
                            style={{
                                width: 25,
                                height: 3,
                                background: color,
                                borderRadius: 4,
                                ...(type === "implements"
                                    ? { backgroundImage: `repeating-linear-gradient(90deg, ${color} 0 5px, transparent 5px 8px)` }
                                    : type === "extends"
                                        ? { backgroundImage: `repeating-linear-gradient(90deg, ${color} 0 3px, transparent 3px 6px)` }
                                        : {}),
                            }}
                        />
                        <span style={{ textTransform: "capitalize" }}>
                            {type}
                        </span>
                    </div>
                ))}
            </div>

            <ReactFlow
                nodes={nodes}
                edges={edges}
                fitView
                minZoom={0.2}
                maxZoom={2}
                onNodeClick={(_, node) => {
                    console.log("Clicked node:", node.id);

                    const selected = graph.nodes.find(
                        (item) => item.id === node.id
                    );

                    console.log("Selected class:", selected);

                    if (selected) {
                        onNodeSelect(selected);
                    }
                  }}
            >
                <Background color="#344253" gap={22} />
                <Controls />
                <MiniMap
                    nodeColor="#75AEEA"
                    maskColor="rgba(21, 27, 36, 0.7)"
                />
            </ReactFlow>
        </div>
    );
}
