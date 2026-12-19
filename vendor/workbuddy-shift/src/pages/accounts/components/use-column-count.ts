import { useEffect, useState } from "react";

/** 网格列间距（`gap-5` = 20px）。 */
export const GRID_GAP = 20;

/** 单列最小宽度：沿用原 auto-fit 口径（compact 300 / 常规 340）。 */
export const COLUMN_MIN_WIDTH = { compact: 300, regular: 340 } as const;

/** 列数上限：窄 / 中 / 宽屏最多三列。 */
const MAX_COLUMNS = 3;

/**
 * 按容器宽度推导列数（纯函数，便于单测）：
 * `count = clamp(1, floor((width + gap) / (minWidth + gap)), MAX_COLUMNS)`。
 *
 * `width <= 0`（容器尚未挂载 / 读数为 0）时退化为单列，不静默丢账号。
 */
export function columnCountForWidth(
  width: number,
  minWidth: number,
  gap: number = GRID_GAP,
): number {
  if (width <= 0) return 1;
  const byWidth = Math.floor((width + gap) / (minWidth + gap));
  return Math.min(MAX_COLUMNS, Math.max(1, byWidth));
}

/**
 * 轮流分列：行优先把卡片轮流分到各列（左列 1、3、5，右列 2、4、6）。
 * 小于列数的尾列自然为空；`columnCount <= 1` 时整体保持原顺序单列返回。
 *
 * 已知取舍（D12）：分列后 DOM 顺序为**列优先**，Tab 键与读屏不再按视觉行序；
 * 卡片内可聚焦元素少、以鼠标点击为主，本轮接受。要严格保序只能改为绝对定位
 * （放弃纯布局方案），本函数只负责分配，不负责定位。
 */
export function distribute<T>(items: readonly T[], columnCount: number): T[][] {
  const count = Math.max(1, Math.floor(columnCount));
  return Array.from({ length: count }, (_, col) => items.filter((_, i) => i % count === col));
}

/**
 * 观察网格容器宽度，返回 `[容器 ref 回调, 当前列数]`。
 *
 * ## 为什么是 callback ref 而不是 `RefObject`
 *
 * 组件在「加载中 / 空态」两条 early return 上不渲染网格，`RefObject` 在首帧还是 `null`；
 * 账号晚到后网格才挂上，而 effect 的依赖（ref 对象、minWidth）没变 → **不会再跑一次**，
 * 观察器永远挂不上、列数卡在 1。用 callback ref 把节点放进 state，节点一出现 effect 就重跑。
 *
 * Hook 必须在组件任何 early return 之前无条件调用（rules-of-hooks）；
 * 环境无 `ResizeObserver`（老环境 / 测试）时保持单列兜底。
 */
export function useColumnCount(
  minWidth: number,
  gap: number = GRID_GAP,
): [(node: HTMLElement | null) => void, number] {
  const [node, setNode] = useState<HTMLElement | null>(null);
  const [columnCount, setColumnCount] = useState(1);

  useEffect(() => {
    if (!node || typeof ResizeObserver === "undefined") return;
    const update = () => setColumnCount(columnCountForWidth(node.clientWidth, minWidth, gap));
    // 先量一次再开观察：首帧（列数 1）到量出真实列数之间会有一次重排，
    // 相比「首屏三列卡顿再跳成一列」更容易接受。
    update();
    const observer = new ResizeObserver(update);
    observer.observe(node);
    return () => observer.disconnect();
  }, [node, minWidth, gap]);

  return [setNode, columnCount];
}
