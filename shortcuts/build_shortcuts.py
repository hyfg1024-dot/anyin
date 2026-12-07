#!/usr/bin/env python3
"""
生成并签名 Apple Watch / macOS 原生快捷指令：
  - 安.shortcut（六项安住：专注 / 深度 / 运动 / 静坐 / 唱诵 / 读经，一键起止 + 勿扰联动）
  - 隐.shortcut（一心不二：1 秒落印「隐」至 iCloud「安隐」日历）
"""

import os
import plistlib
import subprocess
import sys
import uuid

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def new_uuid() -> str:
    return str(uuid.uuid4()).upper()


def var_ref(output_uuid: str, output_name: str) -> dict:
    return {
        "Value": {
            "OutputName": output_name,
            "OutputUUID": output_uuid,
            "Type": "ActionOutput",
        },
        "WFSerializationType": "WFTextTokenAttachment",
    }


def token_string(parts: list) -> dict:
    """
    Build a WFTextTokenString from a list of str and (output_uuid, output_name) tuples.
    """
    text = ""
    attachments = {}
    for part in parts:
        if isinstance(part, str):
            text += part
        else:
            out_uuid, out_name = part
            pos = len(text)
            text += "\ufffc"
            attachments[f"{{{pos}, 1}}"] = {
                "OutputName": out_name,
                "OutputUUID": out_uuid,
                "Type": "ActionOutput",
            }
    return {
        "Value": {
            "attachmentsByRange": attachments,
            "string": text,
        },
        "WFSerializationType": "WFTextTokenString",
    }


def make_yin_shortcut() -> dict:
    u_now = new_uuid()
    u_end = new_uuid()

    actions = [
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.date",
            "WFWorkflowActionParameters": {
                "UUID": u_now,
                "WFDateActionMode": "Current Date",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.adjustdate",
            "WFWorkflowActionParameters": {
                "UUID": u_end,
                "WFDate": var_ref(u_now, "日期"),
                "WFDuration": {
                    "Value": {"Magnitude": "1", "Unit": "min"},
                    "WFSerializationType": "WFQuantityFieldValue",
                },
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.addnewevent",
            "WFWorkflowActionParameters": {
                "ShowWhenRun": False,
                "WFCalendarItemCalendar": "安隐",
                "WFCalendarItemEndDate": var_ref(u_end, "调整后的日期"),
                "WFCalendarItemStartDate": var_ref(u_now, "日期"),
                "WFCalendarItemTitle": "隐",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
            "WFWorkflowActionParameters": {
                "WFNotificationActionBody": "已记",
                "WFNotificationActionSound": False,
                "WFNotificationActionTitle": "隐",
            },
        },
    ]

    return {
        "WFWorkflowActions": actions,
        "WFWorkflowClientVersion": "2612.0.4",
        "WFWorkflowHasOutputFallback": False,
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowIcon": {
            "WFWorkflowIconGlyphNumber": 59767,  # quiet moon/circle glyph
            "WFWorkflowIconStartColor": 2846468607,  # muted slate ink
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowTypes": ["Watch"],
    }


def make_an_shortcut() -> dict:
    u_found = new_uuid()
    u_count = new_uuid()
    u_if = new_uuid()
    u_first = new_uuid()
    u_raw_title = new_uuid()
    u_clean_title = new_uuid()
    u_start = new_uuid()
    u_now_end = new_uuid()

    u_list = new_uuid()
    u_chosen = new_uuid()
    u_now_start = new_uuid()
    u_end_placeholder = new_uuid()

    actions = [
        # 1. 查找「安隐」日历近 1 天内包含「进行中」的日程
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.filter.calendarevents",
            "WFWorkflowActionParameters": {
                "UUID": u_found,
                "WFContentItemFilter": {
                    "Value": {
                        "WFActionParameterFilterPrefix": 1,  # All of the following are true
                        "WFActionParameterFilterTemplates": [
                            {
                                "Operator": 4,  # is
                                "Property": "Calendar",
                                "Removable": True,
                                "Values": {"String": "安隐"},
                            },
                            {
                                "Operator": 99,  # contains
                                "Property": "Title",
                                "Removable": True,
                                "Values": {"String": "进行中"},
                            },
                            {
                                "Operator": 1002,  # is in the last
                                "Property": "Start Date",
                                "Removable": True,
                                "Values": {"Number": 1, "Unit": 16},  # 1 day
                            },
                        ],
                    },
                    "WFSerializationType": "WFContentPredicateTableTemplate",
                },
                "WFContentItemLimitEnabled": True,
                "WFContentItemLimitNumber": 1,
                "WFContentItemSortOrder": "Latest First",
                "WFContentItemSortProperty": "Start Date",
            },
        },
        # 2. 计数
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.count",
            "WFWorkflowActionParameters": {
                "Input": var_ref(u_found, "日历日程"),
                "UUID": u_count,
                "WFCountType": "Items",
            },
        },
        # 3. 如果 > 0：结束当前进行中的「安」
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
            "WFWorkflowActionParameters": {
                "GroupingIdentifier": u_if,
                "WFCondition": 2,  # is greater than
                "WFControlFlowMode": 0,  # If
                "WFInput": {
                    "Type": "Variable",
                    "Variable": var_ref(u_count, "数量"),
                },
                "WFNumberValue": "0",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.getitemfromlist",
            "WFWorkflowActionParameters": {
                "UUID": u_first,
                "WFInput": var_ref(u_found, "日历日程"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.properties.calendarevents",
            "WFWorkflowActionParameters": {
                "UUID": u_raw_title,
                "WFContentItemPropertyName": "Title",
                "WFInput": var_ref(u_first, "列表中的项目"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.text.replace",
            "WFWorkflowActionParameters": {
                "UUID": u_clean_title,
                "WFInput": var_ref(u_raw_title, "标题"),
                "WFReplaceTextFind": " · 进行中",
                "WFReplaceTextReplace": "",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.properties.calendarevents",
            "WFWorkflowActionParameters": {
                "UUID": u_start,
                "WFContentItemPropertyName": "Start Date",
                "WFInput": var_ref(u_first, "列表中的项目"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.date",
            "WFWorkflowActionParameters": {
                "UUID": u_now_end,
                "WFDateActionMode": "Current Date",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.addnewevent",
            "WFWorkflowActionParameters": {
                "ShowWhenRun": False,
                "WFCalendarItemCalendar": "安隐",
                "WFCalendarItemEndDate": var_ref(u_now_end, "日期"),
                "WFCalendarItemStartDate": var_ref(u_start, "开始日期"),
                "WFCalendarItemTitle": var_ref(u_clean_title, "更新后的文本"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.removeevents",
            "WFWorkflowActionParameters": {
                "WFCalendarIncludeFutureEvents": False,
                "WFInputEvents": var_ref(u_first, "列表中的项目"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.dnd.set",
            "WFWorkflowActionParameters": {
                "Enabled": 0,
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
            "WFWorkflowActionParameters": {
                "WFNotificationActionBody": "已结束",
                "WFNotificationActionSound": False,
                "WFNotificationActionTitle": var_ref(u_clean_title, "更新后的文本"),
            },
        },
        # 4. 否则：选择六项之一开始「安」并开启勿扰
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
            "WFWorkflowActionParameters": {
                "GroupingIdentifier": u_if,
                "WFControlFlowMode": 1,  # Otherwise
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.list",
            "WFWorkflowActionParameters": {
                "UUID": u_list,
                "WFItems": ["专注", "深度", "运动", "静坐", "唱诵", "读经"],
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.choosefromlist",
            "WFWorkflowActionParameters": {
                "UUID": u_chosen,
                "WFChooseFromListActionPrompt": "安",
                "WFInput": var_ref(u_list, "列表"),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.date",
            "WFWorkflowActionParameters": {
                "UUID": u_now_start,
                "WFDateActionMode": "Current Date",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.adjustdate",
            "WFWorkflowActionParameters": {
                "UUID": u_end_placeholder,
                "WFDate": var_ref(u_now_start, "日期"),
                "WFDuration": {
                    "Value": {"Magnitude": "1", "Unit": "min"},
                    "WFSerializationType": "WFQuantityFieldValue",
                },
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.addnewevent",
            "WFWorkflowActionParameters": {
                "ShowWhenRun": False,
                "WFCalendarItemCalendar": "安隐",
                "WFCalendarItemEndDate": var_ref(u_end_placeholder, "调整后的日期"),
                "WFCalendarItemStartDate": var_ref(u_now_start, "日期"),
                "WFCalendarItemTitle": token_string(["安 · ", (u_chosen, "选取的项目"), " · 进行中"]),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.dnd.set",
            "WFWorkflowActionParameters": {
                "AssertionType": "Turned Off",
                "Enabled": 1,
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
            "WFWorkflowActionParameters": {
                "WFNotificationActionBody": "已开始",
                "WFNotificationActionSound": False,
                "WFNotificationActionTitle": token_string(["安 · ", (u_chosen, "选取的项目")]),
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
            "WFWorkflowActionParameters": {
                "GroupingIdentifier": u_if,
                "WFControlFlowMode": 2,  # End If
            },
        },
    ]

    return {
        "WFWorkflowActions": actions,
        "WFWorkflowClientVersion": "2612.0.4",
        "WFWorkflowHasOutputFallback": False,
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowIcon": {
            "WFWorkflowIconGlyphNumber": 59771,  # serene leaf/circle glyph
            "WFWorkflowIconStartColor": 1440408063,  # deep pine green
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowTypes": ["Watch"],
    }


def write_and_sign(name: str, workflow: dict) -> None:
    unsigned_path = os.path.join(SCRIPT_DIR, f"{name}.unsigned.shortcut")
    signed_path = os.path.join(SCRIPT_DIR, f"{name}.shortcut")
    with open(unsigned_path, "wb") as f:
        plistlib.dump(workflow, f, fmt=plistlib.FMT_BINARY)

    res = subprocess.run(
        ["shortcuts", "sign", "--mode", "anyone", "--input", unsigned_path, "--output", signed_path],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and os.path.exists(signed_path):
        os.remove(unsigned_path)
        print(f"[ok] 已生成并签名: {signed_path}")
    else:
        print(f"[warn] shortcuts sign 未成功（将在目标 Mac 运行 setup.sh 时签名）: {res.stderr.strip()}")
        # Keep unsigned file as fallback
        os.replace(unsigned_path, signed_path)


def main() -> None:
    write_and_sign("安", make_an_shortcut())
    write_and_sign("隐", make_yin_shortcut())


if __name__ == "__main__":
    main()
