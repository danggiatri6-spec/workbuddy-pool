import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import type { AccountMeta, RenewalAccountOwnership } from "@/lib/types";

import { cardRenewalBadge, renewalCardPresentation } from "../renewal-ownership";
import { RenewalNoticeBar } from "./renewal-notice-bar";

/**
 * ISS-08：续期提示的**卡内两形态**。
 *
 * 旧实现是卡片外的一块 `RenewalOwnerStrip`（自带宽高边框，像第二张卡、抬高卡片起始高度）。
 * 这里钉住三件事：
 * 1. 分流判据只有 `action`：信息态只出 chip、动作态只出条，两者不同时出现；
 * 2. 动作态保留原有的按钮语义（claim / relogin / 交接中）；
 * 3. `cardRenewalBadge` 的判定与文案没有被这次改版改动（回归上述 2026-12-10 的三条结论）。
 */
function account(overrides: Partial<AccountMeta> = {}): AccountMeta {
  return {
    id: "acc-1",
    uid: "uid-1",
    email: null,
    nickname: "测试账号",
    enterpriseName: null,
    expiresAt: null,
    refreshExpiresAt: null,
    refreshedAt: null,
    createdAt: null,
    needsRelogin: false,
    needsReloginReason: null,
    credentialKind: "envelope",
    ...overrides,
  } as AccountMeta;
}

function entry(overrides: Partial<RenewalAccountOwnership> = {}): RenewalAccountOwnership {
  return {
    accountId: "acc-1",
    owner: "official_client",
    generation: 1,
    allowed: false,
    reason: "official_client_owned",
    recovery: "该账号的凭据已交给官方客户端。",
    updatedAt: null,
    updatedBy: null,
    rtJtiPrefix: null,
    ...overrides,
  };
}

function renderBar(
  badge = cardRenewalBadge("primary", entry(), "plain"),
  claiming = false,
): string {
  if (!badge) throw new Error("test setup: badge expected");
  return renderToStaticMarkup(
    createElement(RenewalNoticeBar, {
      account: account(),
      badge,
      claiming,
      onClaim: vi.fn(),
      onRelogin: vi.fn(),
    }),
  );
}

describe("renewalCardPresentation：按 action 分流且互斥", () => {
  it("信息态（action=null）只出 chip，不出提示条", () => {
    const badge = cardRenewalBadge("readonly", entry());
    const { status, notice } = renewalCardPresentation(badge);
    expect(status?.label).toBe("本机只读：不会续期");
    expect(notice).toBeNull();
  });

  it("信息态的 tooltip 取 reason ?? recovery", () => {
    const withReason = renewalCardPresentation({
      label: "所有权待确认",
      tone: "warning",
      reason: "账号所有权未确认",
      recovery: "稍后重试",
      action: null,
      actionLabel: null,
    });
    expect(withReason.status?.detail).toBe("账号所有权未确认");

    const fallback = renewalCardPresentation({
      label: "官方客户端持有（可切回）",
      tone: "warning",
      reason: null,
      recovery: "已保存客户端登录态快照：切号即可恢复，无需重新授权。",
      action: null,
      actionLabel: null,
    });
    expect(fallback.status?.detail).toContain("切号即可恢复");
  });

  it("动作态（claim）只出提示条，不出 chip", () => {
    const badge = cardRenewalBadge("primary", entry(), "plain");
    expect(badge?.action).toBe("claim");
    const { status, notice } = renewalCardPresentation(badge);
    expect(status).toBeNull();
    expect(notice?.action).toBe("claim");
  });

  it("动作态（relogin）只出提示条，不出 chip", () => {
    const badge = cardRenewalBadge("primary", entry({ owner: "revoked", reason: "revoked" }));
    expect(badge?.action).toBe("relogin");
    const { status, notice } = renewalCardPresentation(badge);
    expect(status).toBeNull();
    expect(notice?.action).toBe("relogin");
  });

  it("无徽标：两形态都不出", () => {
    expect(renewalCardPresentation(null)).toEqual({ status: null, notice: null });
  });
});

describe("RenewalNoticeBar：动作态的卡内提示条", () => {
  it("claim：一行标题 + 行内「尝试安全交接」，原因与恢复步骤在可展开区里", () => {
    const html = renderBar();
    expect(html).toContain('role="status"');
    expect(html).toContain("官方客户端持有");
    expect(html).toContain("尝试安全交接");
    expect(html).toContain("<details");
    expect(html).toContain("原因与恢复步骤");
    expect(html).toContain("该账号的凭据已交给官方客户端。");
    // 不再自带卡外块的边框/圆角组合（旧 RenewalOwnerStrip 是 rounded-lg border bg-muted/25）。
    expect(html).not.toContain("rounded-lg");
    expect(html).not.toContain("bg-muted/25");
  });

  it("relogin：按钮走「重新登录（OAuth）」，不给安全交接", () => {
    const badge = cardRenewalBadge("primary", entry({ owner: "revoked", reason: "revoked" }));
    const html = renderBar(badge);
    expect(html).toContain("重新登录（OAuth）");
    expect(html).not.toContain("尝试安全交接");
  });

  it("claiming：按钮显示「交接中…」并禁用", () => {
    const html = renderBar(undefined, true);
    expect(html).toContain("交接中…");
    expect(html).toContain("disabled");
  });

  it("信封账号有登录态快照：只说一次「官方客户端持有」，且不给安全交接", () => {
    const badge = cardRenewalBadge(
      "primary",
      entry({ handoffAvailable: true, recovery: "已保存客户端登录态快照：切回时按快照恢复，无需重新授权。" }),
      "envelope",
    );
    expect(badge?.action).toBeNull();
    // action 为空的徽标不进提示条（它走 chip），这里直接断言组件兜底不渲染。
    expect(
      renderToStaticMarkup(
        createElement(RenewalNoticeBar, {
          account: account(),
          badge: badge!,
          claiming: false,
          onClaim: vi.fn(),
          onRelogin: vi.fn(),
        }),
      ),
    ).toBe("");
  });
});
