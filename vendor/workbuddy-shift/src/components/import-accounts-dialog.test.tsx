import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { ImportPreviewAccount, ImportProbeResult } from "@/lib/types";

import {
  EmptyImportNotice,
  ImportErrorAlert,
  describeImportProgress,
  describeImportShape,
  previewSummary,
  readFailureMessage,
} from "./import-accounts-dialog-feedback";
import {
  ImportProbeReport,
  importAccountsArgs,
  previewLabel,
  probeCounts,
} from "./import-accounts-dialog";

/**
 * Q25 的「结果明确提示」这一段。
 *
 * 能测什么 / 不能测什么（不要在这份文件里假装覆盖了后者）：
 * - 能测：探活结论 → 文案与状态标签（[`ImportProbeReport`] 是纯展示组件，
 *   `renderToStaticMarkup` 能拿到真实 markup）；三个实参的装配（[`importAccountsArgs`]）。
 * - 不能测：勾选复选框 → 调 `api.importAccounts` 这一跳。本工程 Vitest 跑在
 *   **node** 环境（`vitest.config.ts`，无 DOM、未装 happy-dom / @testing-library），
 *   而 Radix `DialogContent` 走 Portal，`renderToStaticMarkup` 下整个弹窗产出空串
 *   （同 `session-copy-tab.test.tsx` 的注释）。所以「勾选后第三参为 true」用纯函数
 *   钉住装配口径，交互层交给浏览器自动化验收。
 */

function probe(overrides: Partial<ImportProbeResult> & { index: number }): ImportProbeResult {
  return {
    accountId: `acc-${overrides.index}`,
    uid: `uid-${overrides.index}`,
    nickname: `账号${overrides.index}`,
    email: null,
    status: "valid",
    httpStatus: 200,
    reason: null,
    ...overrides,
  };
}

describe("导入探活结论的展示口径", () => {
  it("有失效账号时给出「需重新登录」文案与红色状态标签", () => {
    const probes = [
      probe({ index: 0, status: "invalid", httpStatus: 401, reason: "服务端返回 401" }),
      probe({ index: 1, status: "valid" }),
    ];
    const html = renderToStaticMarkup(<ImportProbeReport probes={probes} />);

    expect(html).toContain("1 个账号的凭据已失效，需重新登录（仍已导入）");
    expect(html).toContain("需重新登录");
    expect(html).toContain("账号0");
    // 有效账号不进问题列表：列表只列失效/未探活。
    expect(html).not.toContain("账号1");
    expect(html).not.toContain("个账号凭据有效");
  });

  it("全部有效时不出现警告块，只留一行有效计数", () => {
    const probes = [probe({ index: 0 }), probe({ index: 1 })];
    const html = renderToStaticMarkup(<ImportProbeReport probes={probes} />);

    expect(html).toContain("2 个账号凭据有效");
    expect(html).not.toContain("需重新登录");
    expect(html).not.toContain("未能探活");
    // 警告块的锚点属性一个都不该出现。
    expect(html).not.toContain("data-import-probe-report");
  });

  it("未知（403 / 网络失败 / 加密凭据）走黄色提示，不能说成失效", () => {
    const probes = [
      probe({ index: 0, status: "unknown", httpStatus: 403, reason: "权限不足" }),
      probe({ index: 1, status: "invalid", httpStatus: 401 }),
    ];
    const html = renderToStaticMarkup(<ImportProbeReport probes={probes} />);

    expect(html).toContain("1 个账号未能探活（网络或加密凭据），建议稍后手动刷新确认");
    expect(html).toContain("未探活");
    expect(html).toContain("需重新登录");
  });

  it("没有探活结论（跳过检查 / 加密导入 / 旧后端）时什么都不渲染", () => {
    expect(renderToStaticMarkup(<ImportProbeReport probes={[]} />)).toBe("");
  });

  it("问题条目超过 20 条时折叠，并给出「显示全部 N 条」", () => {
    const probes = Array.from({ length: 25 }, (_, index) =>
      probe({ index, status: "invalid", httpStatus: 401 }),
    );
    const html = renderToStaticMarkup(<ImportProbeReport probes={probes} />);

    expect(html).toContain("25 个账号的凭据已失效");
    expect(html).toContain("显示全部 25 条");
    expect(html).toContain("账号19");
    expect(html).not.toContain("账号20");
  });

  it("昵称缺失时回退到邮箱 / uid / id 前 8 位", () => {
    const probes = [
      probe({ index: 0, nickname: null, email: "a@example.com", status: "invalid" }),
      probe({ index: 1, nickname: null, email: null, uid: "uid-only", status: "invalid" }),
      probe({
        index: 2,
        nickname: null,
        email: null,
        uid: null,
        accountId: "0123456789abcdef",
        status: "invalid",
      }),
    ];
    const html = renderToStaticMarkup(<ImportProbeReport probes={probes} />);

    expect(html).toContain("a@example.com");
    expect(html).toContain("uid-only");
    expect(html).toContain("01234567");
    expect(html).not.toContain("0123456789abcdef");
  });

  it("计数只认三个已知状态，未知取值不会被算成有效", () => {
    const probes = [
      probe({ index: 0 }),
      // 后端将来新增状态：这里用强转模拟，验证它既不进 valid 也不进 unknown。
      { ...probe({ index: 1 }), status: "pending" } as unknown as ImportProbeResult,
    ];
    expect(probeCounts(probes)).toEqual({ invalid: 0, unknown: 0, valid: 1 });
  });
});

describe("导入实参装配（跳过有效性检查）", () => {
  it("勾选跳过检查时第三参为 true", () => {
    expect(importAccountsArgs("[]", [0, 2], true)).toEqual(["[]", [0, 2], true]);
  });

  it("不勾时第三参为 false，前两参与改造前一致", () => {
    const [text, indexes, skip] = importAccountsArgs('{"a":1}', new Set([1]), false);
    expect(text).toBe('{"a":1}');
    expect(indexes).toEqual([1]);
    expect(skip).toBe(false);
  });
});

describe("导入弹窗静默分支（ISS-04）", () => {
  it("读取失败：错误文案带读取失败前缀与占用提示，并落在错误 Alert 上", () => {
    expect(readFailureMessage("文件被其它程序占用")).toBe(
      "文件读取失败：文件被其它程序占用，请确认文件未被其它程序占用",
    );
    const html = renderToStaticMarkup(
      <ImportErrorAlert message="文件读取失败：文件被其它程序占用，请确认文件未被其它程序占用" />,
    );
    expect(html).toContain("文件读取失败");
    expect(html).toContain("请确认文件未被其它程序占用");
  });

  it("非法 JSON：诊断行识别为非 JSON；解析失败走同一错误 Alert 展示后端文案", () => {
    expect(describeImportShape("{ 不是合法 JSON")).toBe("非 JSON");
    const html = renderToStaticMarkup(
      <ImportErrorAlert message="文件内容应为 JSON 数组（账号列表）" />,
    );
    expect(html).toContain("文件内容应为 JSON 数组");
  });

  it("0 条：空结果标题、三条原因与旧版导出引导全部可见", () => {
    const html = renderToStaticMarkup(<EmptyImportNotice />);
    expect(html).toContain("这个文件里没有可导入的账号");
    expect(html).toContain("不是账号导出文件");
    expect(html).toContain("账号列表为空");
    expect(html).toContain("全部被识别为第三方加密池密文");
    expect(html).toContain(
      "旧版工作流导出文件不支持导入，请用 OAuth 重新登录，或从官方客户端只读接回。",
    );
  });

  it("正常 N 条：计数行与账号展示名可见", () => {
    expect(previewSummary(3, 2)).toBe("共 3 个账号，已选 2 个");
    const account: ImportPreviewAccount = {
      index: 0,
      uid: "u-1",
      nickname: "测试账号",
      email: "a@example.com",
      hasToken: true,
      encrypted: false,
    };
    expect(previewLabel(account)).toBe("测试账号");
  });

  it("诊断行解析中显示「读取中…」，解析完成后再给形状", () => {
    expect(describeImportProgress("", true)).toBe("读取中…");
    expect(describeImportProgress("[]", false)).toBe("array(0)");
  });

  it("诊断行形状：数组 / 对象键 / 其它类型 / 空文本", () => {
    expect(describeImportShape("[]")).toBe("array(0)");
    expect(describeImportShape('{"accounts": [1], "uid": "u"}')).toBe("对象键: accounts, uid");
    expect(describeImportShape("123")).toBe("number");
    expect(describeImportShape("   ")).toBe("空文件");
  });
});
