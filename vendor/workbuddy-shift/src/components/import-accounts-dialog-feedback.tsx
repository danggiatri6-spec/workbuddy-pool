import { Alert, AlertDescription } from "@/components/ui/alert";

/**
 * 「导入账号」弹窗的**反馈文案与展示块**（ISS-04，issue #96）。
 *
 * 从 `import-accounts-dialog.tsx` 抽出来的理由：弹窗主体负责「选文件 → 读取 → 预览 → 导入」的
 * 状态机，这里只负责「四种现场各自说什么」。两者变化原因不同——文案/原因清单几乎每轮都在
 * 打磨，状态机不该跟着整文件重排；抽开后弹窗回到 500 行以内（`scripts/check-structure.mjs`
 * 的长文件门禁）。
 *
 * 所有函数都是纯函数或纯展示组件，`renderToStaticMarkup` 能直接拿到真实 markup。
 */

/** 文件读取失败的错误文案（`onerror` / `onabort` / 超时共用同一分支）。 */
export function readFailureMessage(reason: string): string {
  return `文件读取失败：${reason}，请确认文件未被其它程序占用`;
}

/**
 * 诊断行的顶层形状描述：数组 → `array(N)`；对象 → 前 3 个键；其它类型 → 类型名；
 * JSON 非法 → `非 JSON`；空文本 → `空文件`。
 */
export function describeImportShape(text: string): string {
  if (!text.trim()) return "空文件";
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return "非 JSON";
  }
  if (Array.isArray(parsed)) return `array(${parsed.length})`;
  if (parsed !== null && typeof parsed === "object") {
    const keys = Object.keys(parsed as Record<string, unknown>)
      .slice(0, 3)
      .join(", ");
    return `对象键: ${keys}`;
  }
  return typeof parsed;
}

/**
 * 诊断行进度描述：正在解析时先给「读取中…」——此时 `fileText` 还没回来，
 * 不能套用形状识别（否则会误报「空文件」）；解析完成后再走形状描述。
 */
export function describeImportProgress(fileText: string, parsing: boolean): string {
  if (parsing) return "读取中…";
  return describeImportShape(fileText);
}

/**
 * 零结果分支：文件已选、解析完成、无报错，但一条可导入账号都没有。
 *
 * 三种常见原因并列给出，并明确旧版工作流导出不支持导入（D4），避免用户反复选择
 * 同一类文件后以为工具卡死。
 */
export function EmptyImportNotice() {
  return (
    <div className="space-y-2 rounded-lg border border-warning-border bg-warning-soft px-3 py-2 text-sm">
      <p className="font-medium">这个文件里没有可导入的账号</p>
      <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
        <li>不是账号导出文件</li>
        <li>账号列表为空</li>
        <li>全部被识别为第三方加密池密文</li>
      </ul>
      <p className="text-muted-foreground">
        旧版工作流导出文件不支持导入，请用 OAuth 重新登录，或从官方客户端只读接回。
      </p>
    </div>
  );
}

/** 错误分支（读取失败 / 解析失败共用）：destructive Alert 展示后端或读取侧文案。 */
export function ImportErrorAlert({ message }: { message: string }) {
  return (
    <Alert variant="destructive">
      <AlertDescription>{message}</AlertDescription>
    </Alert>
  );
}

/** 预览列表头部计数行：`共 N 个账号，已选 M 个`。 */
export function previewSummary(total: number, selected: number): string {
  return `共 ${total} 个账号，已选 ${selected} 个`;
}
