import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { AccountMeta } from "@/lib/types";

import type { RenewalCardBadge } from "../renewal-ownership";

/**
 * 账号卡内的续期提示条（ISS-08，**需要动作**形态）。
 *
 * 为什么从「卡外块」搬进来：旧实现 `RenewalOwnerStrip` 是网格项里 `AccountCard` 的兄弟节点，
 * 自带边框圆角，视觉上像「第二张卡」，还把该卡起始高度整体抬高（与行对齐空洞叠加后更明显）。
 * 现在只有 `action === claim | relogin`（真的需要用户动手）才出这条，且渲染在卡片**内部**
 * （头部之后、积分区之前）；`action === null` 的纯信息形态走标题行 chip，不再占高度。
 *
 * 分工边界：`cardRenewalBadge` 的判定与文案一个字都不改（那是后端 owner 状态的前端投影）；
 * 本组件只负责把 `claim` / `relogin` 画成一行文字 + 行内按钮，长的原因与恢复步骤收进展开区。
 */
export function RenewalNoticeBar({
  account,
  badge,
  claiming,
  onClaim,
  onRelogin,
}: {
  account: AccountMeta;
  /** `cardRenewalBadge` 的结果；`action === null` 时本组件渲染空（防御：正常由调用方分流）。 */
  badge: RenewalCardBadge;
  /** 该账号是否正在执行安全交接（同一时刻只允许一个）。 */
  claiming: boolean;
  onClaim: (accountId: string) => void;
  /** 打开该账号的 OAuth 重新登录弹窗（与「添加账号」同一流程，成功后写回这条记录）。 */
  onRelogin: (account: AccountMeta) => void;
}) {
  if (badge.action === null) return null;
  return (
    <div
      role="status"
      data-renewal-notice
      className="rounded-md bg-warning-soft px-3 py-2 text-[11px] leading-4"
    >
      <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <span className="min-w-0 font-medium text-warning-foreground">{badge.label}</span>
        <span className="min-w-0 flex-1" />
        {badge.action === "claim" ? (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="h-6 shrink-0 rounded-md px-2 text-[11px]"
            disabled={claiming}
            onClick={() => onClaim(account.id)}
            title="官方客户端已退出且本机 live 明文可验证时，把这代凭据交给本机（不发网络请求）"
          >
            {claiming ? <Loader2 className="animate-spin" /> : null}
            {claiming ? "交接中…" : badge.actionLabel}
          </Button>
        ) : (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="h-6 shrink-0 rounded-md px-2 text-[11px]"
            onClick={() => onRelogin(account)}
          >
            {badge.actionLabel}
          </Button>
        )}
      </div>
      {badge.reason || badge.recovery ? (
        // `<details>`：默认收起（这条本身只占一行），展开后才是原因与恢复步骤；
        // 原生 `summary` 自带展开态语义（读屏会播报 expanded / collapsed）。
        <details className="mt-1">
          <summary className="cursor-pointer select-none text-muted-foreground hover:text-foreground">
            原因与恢复步骤
          </summary>
          {badge.reason ? (
            <p className="mt-1 text-muted-foreground">{badge.reason}</p>
          ) : null}
          {badge.recovery ? (
            <p className="mt-1 text-muted-foreground/80">{badge.recovery}</p>
          ) : null}
        </details>
      ) : null}
    </div>
  );
}
