import { describe, expect, it } from "vitest";

import { columnCountForWidth, distribute, GRID_GAP } from "./use-column-count";

// 本文件只测纯函数：`useColumnCount` 依赖 ResizeObserver 与 effect，测试环境为 node
// （无 DOM、effect 不执行），不在此 mock；列数推导与分列规则由下面两条纯函数钉住。

describe("distribute：行优先轮流分列", () => {
  it("n=1：单列保持原顺序", () => {
    const items = [1, 2, 3, 4, 5, 6, 7];
    expect(distribute(items, 1)).toEqual([items]);
  });

  it("n=2：7 条 → 左列 1、3、5、7，右列 2、4、6", () => {
    const items = [1, 2, 3, 4, 5, 6, 7];
    expect(distribute(items, 2)).toEqual([
      [1, 3, 5, 7],
      [2, 4, 6],
    ]);
  });

  it("n=3：7 条 → 列内按行优先顺序轮流", () => {
    const items = [1, 2, 3, 4, 5, 6, 7];
    expect(distribute(items, 3)).toEqual([
      [1, 4, 7],
      [2, 5],
      [3, 6],
    ]);
  });

  it("n=3：11 条不丢不重，列内保持原顺序", () => {
    const items = Array.from({ length: 11 }, (_, i) => i + 1);
    const columns = distribute(items, 3);
    expect(columns).toEqual([
      [1, 4, 7, 10],
      [2, 5, 8, 11],
      [3, 6, 9],
    ]);
    const flat = columns.flat().sort((a, b) => a - b);
    expect(flat).toEqual(items);
  });

  it("空数组返回 n 个空列", () => {
    expect(distribute([], 1)).toEqual([[]]);
    expect(distribute([], 2)).toEqual([[], []]);
    expect(distribute([], 3)).toEqual([[], [], []]);
  });

  it("列数非法（<=0）退化为单列，不丢条目", () => {
    const items = [1, 2, 3];
    expect(distribute(items, 0)).toEqual([items]);
    expect(distribute(items, -2)).toEqual([items]);
  });
});

describe("columnCountForWidth：按容器宽度推导列数", () => {
  // 常规档 minWidth 340，gap 20，分母 360。
  const regular = (width: number) => columnCountForWidth(width, 340, GRID_GAP);

  it("窄宽 → 单列", () => {
    expect(regular(300)).toBe(1);
    expect(regular(360)).toBe(1);
  });

  it("中等宽度 → 两列", () => {
    expect(regular(700)).toBe(2);
  });

  it("宽屏 → 三列，且上限封顶 3", () => {
    expect(regular(1060)).toBe(3);
    expect(regular(1400)).toBe(3);
  });

  it("compact 档 minWidth 300：分母 320", () => {
    const compact = (width: number) => columnCountForWidth(width, 300, GRID_GAP);
    expect(compact(300)).toBe(1);
    expect(compact(620)).toBe(2);
    expect(compact(940)).toBe(3);
  });

  it("宽度读数为 0 / 负数时退化为单列", () => {
    expect(regular(0)).toBe(1);
    expect(regular(-100)).toBe(1);
  });
});
