import { useRef } from "react";

import { CheckCircle2, Loader2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { displayName } from "@/lib/account-display";
import type { AccountMeta } from "@/lib/types";

import type { RenewalOwnershipController } from "../hooks/use-renewal-ownership";
import { cardRenewalBadge, renewalActionQueue } from "../renewal-ownership";

/**
 * ISS-10（issue #100）：迁移期的「逐个处理」面板。
 *
 * 为什么需要它：所有权记录缺失时（首次从旧版本升级），**每一个**账号都要各自确认一次，
 * 而卡片上原来给的是「尝试安全交接」——信封凭据下这个动作必然失败，用户点 5 次、失败
 * 5 次，还得自己在卡片堆里找下一张。这个面板把需要动手的账号列成一条队列，进度是**派生**
 * 的（完成一个，快照一刷新它就从列表里消失），不额外存「已完成」状态，避免两份真相。
 *
 * 边界：不做任何判定，队列与按钮文案全部来自 `cardRenewalBadge`（与卡片同源）；
 * 不直接发网络请求——`relogin` 走页面既有的 OAuth 弹窗，`claim` 走既有控制器。
 */
export function RenewalMigrationPanel({
  accounts,
  renewal,
  onRelogin,
  onClose,
}: {
  /** 当前页面可见的账号（顺序沿用页面排序）。 */
  accounts: readonly AccountMeta[];
  renewal: RenewalOwnershipController;
  /** 打开该账号的 OAuth 重新登录弹窗（与「添加账号」同一流程）。 */
  onRelogin: (account: AccountMeta) => void;
  onClose: () => void;
}) {
  const queue = renewalActionQueue(renewal.role, accounts, renewal.map);
  // 打开时的队列快照：只用于算「已完成 x / 共 n」，不参与任何判定。挂载时取一次即可。
  const baseline = useRef<string[]>(queue.map((item) => item.accountId));
  const remaining = new Set(queue.map((item) => item.accountId));
  const total = baseline.current.length;
  const done = baseline.current.filter((id) => !remaining.has(id)).length;

  return (
    <section
      aria-label="逐个处理待确认账号"
      className="mb-4 rounded-xl border border-warning-border bg-warning-soft px-4 py-3 text-xs leading-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[13px] font-semibold text-foreground">
            逐个处理：还剩 {queue.length} 个账号
            {total > 0 ? (
              <span className="ml-1 font-normal text-muted-foreground tabular-nums">
                （已完成 {done} / 共 {total}）
              </span>
            ) : null}
          </p>
          <p className="mt-0.5 text-muted-foreground">
            每个账号登录一次即可，做完就长期有效；过程中不会发出任何续期请求，账号数据也不会丢。
          </p>
        </div>
        <Button type="button" size="sm" variant="ghost" className="h-7 shrink-0" onClick={onClose}>
          <X />
          收起
        </Button>
      </div>

      {queue.length === 0 ? (
        <p className="mt-2 flex items-center gap-1.5 font-medium text-success">
          <CheckCircle2 className="size-4 shrink-0" />
          这一批都处理完了，卡片上的提示会自动消失。
        </p>
      ) : (
        <ul className="mt-2 space-y-1.5">
          {queue.map((item) => {
            const account = accounts.find((candidate) => candidate.id === item.accountId);
            if (!account) return null;
            const badge = cardRenewalBadge(renewal.role, renewal.map.get(account.id), account.credentialKind);
            const claiming = renewal.claimingId === account.id;
            return (
              <li
                key={item.accountId}
                className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-border/60 bg-background/70 px-2.5 py-1.5"
              >
                <span className="min-w-0 truncate font-medium text-foreground">
                  {displayName(account)}
                </span>
                <span className="shrink-0 text-muted-foreground">{badge?.label ?? "待确认"}</span>
                <span className="min-w-0 flex-1" />
                {item.action === "claim" ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-6 shrink-0 rounded-md px-2 text-[11px]"
                    disabled={claiming}
                    onClick={() => renewal.claim(account.id)}
                  >
                    {claiming ? <Loader2 className="animate-spin" /> : null}
                    {claiming ? "交接中…" : (badge?.actionLabel ?? "尝试安全交接")}
                  </Button>
                ) : (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-6 shrink-0 rounded-md px-2 text-[11px]"
                    onClick={() => onRelogin(account)}
                  >
                    {badge?.actionLabel ?? "重新登录（OAuth）"}
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}

      <p className="mt-2 text-[11px] text-muted-foreground/75">
        官方客户端正在登录的那个账号不会出现在这里——它本来就不该由本机续期。
      </p>
    </section>
  );
}
