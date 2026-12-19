import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { AccountMeta, RateLimitBorrowed, RateLimitEntry } from "@/lib/types";

import { TooltipProvider } from "@/components/ui/tooltip";

import { AccountStatusChips } from "./status-chips";

/**
 * ISS-11（issue #101）：模型限流的**卡面可读性**。
 *
 * 用户原话：「提示没掉，那么就不知道什么时间频率重置了。可以为账号增加频率限制的状态
 * 和限制的时间显示吗？」数据链路本来就是通的（hook → 台账 → `/api/rate-limits`），
 * 问题全在呈现：紧凑模式默认开启，徽标过去只是**一个无文字的 Gauge 图标**，重置时刻
 * 藏在 tooltip 里。
 *
 * 这里钉住四条，都是这次改动的判据：
 * 1. 两种卡片形态都**直接给出恢复时刻**（紧凑只给时刻，常规带模型短名）；
 * 2. 自有记录优先：账号**自己**被限流时不再走 `borrowed` 兜底文案（过去会写成
 *    「WorkBuddy 限流至 …」「来自 WorkBuddy 的记录」，像在指别处，还顶掉模型名）；
 * 3. `borrowed` 只在该账号**没有任何自有记录**时兜底（VS Code 无记录的原始场景）；
 * 4. 多模型取「最早恢复」上卡面，其余进摘要，条数以角标表示。
 */

const HOUR = 3_600_000;
/** 2026-12-12 08:57 本地时刻对应「明天 08:57」（now 取前一天 22:00）。 */
const NOW = new Date(2026, 11, 11, 22, 0, 0).getTime();
const RESET_EARLY = new Date(2026, 11, 12, 8, 57, 0).getTime();
const RESET_LATE = new Date(2026, 11, 12, 14, 30, 0).getTime();

function account(overrides: Partial<AccountMeta> = {}): AccountMeta {
  return {
    id: "acc-1",
    uid: "u-1",
    email: null,
    nickname: "测试账号",
    enterpriseName: null,
    expiresAt: null,
    refreshExpiresAt: null,
    refreshedAt: null,
    createdAt: null,
    needsRelogin: false,
    needsReloginReason: null,
    needsReloginAt: null,
    reloginFailureKind: null,
    lastCheckedAt: null,
    lastUsedAt: null,
    lastUsedClient: null,
    variant: "cn",
    credentialKind: "plain",
    disabled: false,
    mark: null,
    ...overrides,
  } as AccountMeta;
}

function limit(overrides: Partial<RateLimitEntry> = {}): RateLimitEntry {
  return {
    model: "claude-sonnet-4-5-20250929",
    resetAt: RESET_EARLY,
    firstSeenAt: NOW - HOUR,
    hitCount: 1,
    source: "workbuddy-cn",
    ...overrides,
  };
}

function render(
  rateLimits: RateLimitEntry[] | undefined,
  options: { compact?: boolean; borrowed?: RateLimitBorrowed | null } = {},
): string {
  return renderToStaticMarkup(
    createElement(
      TooltipProvider,
      null,
      createElement(AccountStatusChips, {
        account: account(),
        activeProductCount: 0,
        compact: options.compact ?? false,
        now: NOW,
        rateLimits,
        rateLimitBorrowed: options.borrowed ?? undefined,
      }),
    ),
  );
}

/** 卡面上**可见**的那段文字（`aria-label` 是给读屏与 +N 用的完整摘要，不算「看到」）。 */
function visible(html: string): string | null {
  const match = html.match(/<span class="truncate">([^<]*)<\/span>/);
  return match ? match[1] : null;
}

describe("限额徽标：卡面直接给出恢复时刻", () => {
  it("紧凑卡只给时刻（模型名进 tooltip，不挤占账号名）", () => {
    const html = render([limit()], { compact: true });
    expect(visible(html)).toBe("明天 08:57");
    expect(html).toContain('aria-label="模型限额：');
  });

  it("常规卡带模型短名与恢复时刻", () => {
    const html = render([limit()]);
    expect(visible(html)).toBe("明天 08:57 恢复 · sonnet-4-5");
  });

  it("多个模型：最早恢复的写进卡面，完整列表留在摘要，条数上角标", () => {
    const html = render([
      limit({ model: "claude-opus-4-1-20250805", resetAt: RESET_LATE }),
      limit(),
    ]);
    // 卡面取最早恢复的那条
    expect(visible(html)).toBe("明天 08:57 恢复 · sonnet-4-5");
    // 另一条仍在摘要里（tooltip 正文与 +N 详情同源）
    expect(html).toContain("claude-opus-4-1-20250805");
    // 角标（2 条受限）
    expect(html).toContain(">2</span>");
  });

  it("未知模型不把「未知模型」写到卡面，只给时刻", () => {
    const html = render([limit({ model: null })]);
    expect(visible(html)).toBe("限额至 明天 08:57");
  });

  it("已过恢复时刻的条目不再渲染", () => {
    const html = render([limit({ resetAt: NOW - 1 })]);
    expect(html).not.toContain("限额");
  });
});

describe("限额徽标：自有记录优先于跨客户端兜底", () => {
  it("本账号本客户端的限流，不再被渲染成「来自 WorkBuddy 的记录」", () => {
    const html = render([limit()], {
      // 后端对同一来源也会产出 borrowed（历史行为），前端必须让自有记录赢
      borrowed: {
        model: "claude-sonnet-4-5-20250929",
        resetAt: RESET_EARLY,
        source: "workbuddy-cn",
        sourceLabel: "WorkBuddy",
      },
    });
    // 走自有分支：摘要以「模型限额：」开头，按时刻与模型描述
    expect(html).toContain('aria-label="模型限额：');
    // 不是兜底分支的「X 限流至 …」措辞
    expect(html).not.toContain("限流至 明天 08:57");
  });

  it("没有任何自有记录时才用兜底提示（VS Code 无记录的原始场景）", () => {
    const html = render(undefined, {
      borrowed: {
        model: null,
        resetAt: RESET_LATE,
        source: "workbuddy-cn",
        sourceLabel: "WorkBuddy",
      },
    });
    expect(html).toContain('aria-label="WorkBuddy 限流至 明天 14:30"');
  });

  it("兜底也过期时不渲染任何限额徽标", () => {
    const html = render(undefined, {
      borrowed: {
        model: null,
        resetAt: NOW - 1,
        source: "workbuddy-cn",
        sourceLabel: "WorkBuddy",
      },
    });
    expect(html).not.toContain("限额");
  });
});
