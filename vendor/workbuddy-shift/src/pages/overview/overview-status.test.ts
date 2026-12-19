import { describe, expect, it } from "vitest";

import { evaluateStatus, type StatusFacts } from "./overview-status";

/** 最小事实：只写用例关心的字段，其余按「未命中 / 配置未读到」处理。 */
function facts(overrides: Partial<StatusFacts> = {}): StatusFacts {
  return {
    needsRelogin: false,
    needsReloginConfirmed: false,
    credentialKind: "plain",
    envelopeReadable: null,
    envelopeProbeFailed: false,
    atRest: false,
    liveUnreadable: false,
    activeClient: false,
    officialInUse: false,
    expired: false,
    expiryRemainingText: null,
    expiringSoon: false,
    keepaliveDays: null,
    excluded: null,
    onlyWhenDue: null,
    creditKind: null,
    creditAttempts: 0,
    creditMessage: null,
    creditRetryText: null,
    creditNever: false,
    ...overrides,
  };
}

/**
 * ISS-09：`needsAction` 的判据是「是否需要用户动作」（D17 / D18），不是「严重度 ≠ normal」。
 * 徽标 / 建议行 / 排序优先级不受这份判据影响，这里只钉住分组与计数口径。
 */
describe("ISS-09：needsAction 按是否需要用户动作判定", () => {
  it("official 档（官方在用 / 读不到凭据 / active_client）一律不进待处理", () => {
    const inUse = evaluateStatus(facts({ officialInUse: true, keepaliveDays: 7 }));
    const activeClient = evaluateStatus(facts({ activeClient: true, keepaliveDays: 7 }));
    const liveUnreadable = evaluateStatus(facts({ liveUnreadable: true }));
    expect(inUse.severity).toBe("official");
    expect(activeClient.severity).toBe("official");
    expect(liveUnreadable.severity).toBe("official");
    expect(inUse.needsAction).toBe(false);
    expect(activeClient.needsAction).toBe(false);
    expect(liveUnreadable.needsAction).toBe(false);
  });

  it("保活关闭（keepaliveDays <= 0）仍需要动作（去设置开保活）", () => {
    const status = evaluateStatus(facts({ keepaliveDays: 0 }));
    expect(status.severity).toBe("keepalive");
    expect(status.needsAction).toBe(true);
  });

  it("已排除 / 仅临期续期是用户已定策略，不进待处理", () => {
    const excluded = evaluateStatus(facts({ keepaliveDays: 7, excluded: true }));
    const onlyWhenDue = evaluateStatus(facts({ keepaliveDays: 7, onlyWhenDue: true }));
    expect(excluded.severity).toBe("keepalive");
    expect(onlyWhenDue.severity).toBe("keepalive");
    expect(excluded.needsAction).toBe(false);
    expect(onlyWhenDue.needsAction).toBe(false);
  });

  it("已确认吊销仍需要动作", () => {
    const status = evaluateStatus(facts({ needsRelogin: true, needsReloginConfirmed: true }));
    expect(status.severity).toBe("revoked");
    expect(status.needsAction).toBe(true);
  });

  it("回归：临期与积分异常仍计入需要处理", () => {
    expect(evaluateStatus(facts({ expiringSoon: true, keepaliveDays: 7 })).needsAction).toBe(true);
    expect(
      evaluateStatus(facts({ creditKind: "network", creditMessage: "网络连接失败" })).needsAction,
    ).toBe(true);
  });
});
