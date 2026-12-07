import EventKit
import Foundation

let calendarName = "安隐"
let anCategories = ["专注", "深度", "运动", "静坐", "唱诵", "读经"]

struct JsonOutput {
    static func printJSON(_ obj: Any) {
        if let data = try? JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys]),
           let str = String(data: data, encoding: .utf8) {
            print(str)
        }
    }

    static func fail(_ message: String, code: Int32 = 1) -> Never {
        printJSON(["ok": false, "error": message])
        exit(code)
    }
}

func isoFormatter() -> ISO8601DateFormatter {
    let f = ISO8601DateFormatter()
    f.formatOptions = [.withInternetDateTime]
    f.timeZone = TimeZone.current
    return f
}

func parseISO(_ s: String) -> Date? {
    let f1 = ISO8601DateFormatter()
    f1.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
    if let d = f1.date(from: s) { return d }
    let f2 = ISO8601DateFormatter()
    f2.formatOptions = [.withInternetDateTime]
    if let d = f2.date(from: s) { return d }

    let df = DateFormatter()
    df.locale = Locale(identifier: "en_US_POSIX")
    df.timeZone = TimeZone.current
    for fmt in ["yyyy-MM-dd'T'HH:mm:ss", "yyyy-MM-dd'T'HH:mm", "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm"] {
        df.dateFormat = fmt
        if let d = df.date(from: s) { return d }
    }
    return nil
}

func requestCalendarAccess(store: EKEventStore) -> Bool {
    let sem = DispatchSemaphore(value: 0)
    var grantedResult = false
    if #available(macOS 14.0, *) {
        store.requestFullAccessToEvents { granted, _ in
            grantedResult = granted
            sem.signal()
        }
    } else {
        store.requestAccess(to: .event) { granted, _ in
            grantedResult = granted
            sem.signal()
        }
    }
    sem.wait()
    return grantedResult
}

func requestReminderAccess(store: EKEventStore) -> Bool {
    let sem = DispatchSemaphore(value: 0)
    var grantedResult = false
    if #available(macOS 14.0, *) {
        store.requestFullAccessToReminders { granted, _ in
            grantedResult = granted
            sem.signal()
        }
    } else {
        store.requestAccess(to: .reminder) { granted, _ in
            grantedResult = granted
            sem.signal()
        }
    }
    sem.wait()
    return grantedResult
}

func findCalendar(store: EKEventStore) -> EKCalendar? {
    let cals = store.calendars(for: .event).filter { $0.title == calendarName }
    if let icloud = cals.first(where: { $0.source.title.lowercased().contains("icloud") }) {
        return icloud
    }
    return cals.first
}

func ensureCalendar(store: EKEventStore) -> (EKCalendar, Bool) {
    if let existing = findCalendar(store: store) {
        return (existing, false)
    }
    let cal = EKCalendar(for: .event, eventStore: store)
    cal.title = calendarName

    let sources = store.sources
    if let icloud = sources.first(where: { $0.sourceType == .calDAV && $0.title.lowercased().contains("icloud") }) {
        cal.source = icloud
    } else if let caldav = sources.first(where: { $0.sourceType == .calDAV }) {
        cal.source = caldav
    } else if let def = store.defaultCalendarForNewEvents?.source {
        cal.source = def
    } else if let local = sources.first(where: { $0.sourceType == .local }) {
        cal.source = local
    } else {
        JsonOutput.fail("未找到可用的日历账户，请先在系统日历中登录 iCloud。")
    }

    do {
        try store.saveCalendar(cal, commit: true)
        return (cal, true)
    } catch {
        JsonOutput.fail("创建「安隐」日历失败：\(error.localizedDescription)")
    }
}

func findReminderList(store: EKEventStore) -> EKCalendar? {
    let lists = store.calendars(for: .reminder).filter { $0.title == calendarName }
    if let icloud = lists.first(where: { $0.source.title.lowercased().contains("icloud") }) {
        return icloud
    }
    return lists.first
}

func ensureReminderList(store: EKEventStore) -> EKCalendar {
    if let existing = findReminderList(store: store) {
        return existing
    }
    let list = EKCalendar(for: .reminder, eventStore: store)
    list.title = calendarName
    let sources = store.sources
    if let icloud = sources.first(where: { $0.sourceType == .calDAV && $0.title.lowercased().contains("icloud") }) {
        list.source = icloud
    } else if let def = store.defaultCalendarForNewReminders()?.source {
        list.source = def
    } else if let local = sources.first(where: { $0.sourceType == .local }) {
        list.source = local
    } else {
        JsonOutput.fail("未找到可用的提醒事项账户。")
    }
    do {
        try store.saveCalendar(list, commit: true)
        return list
    } catch {
        JsonOutput.fail("创建「安隐」提醒列表失败：\(error.localizedDescription)")
    }
}

func serializeEvent(_ ev: EKEvent) -> [String: Any] {
    let title = (ev.title ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    let fmt = isoFormatter()
    let startStr = fmt.string(from: ev.startDate)
    let endStr = fmt.string(from: ev.endDate)
    let durationMin = max(1, Int(round(ev.endDate.timeIntervalSince(ev.startDate) / 60.0)))

    var type = "an"
    var category = "专注"
    var inProgress = false

    if title == "隐" || title.hasPrefix("隐 ") || title.hasPrefix("隐·") || title.hasPrefix("隐 ·") || title.hasPrefix("[隐]") {
        type = "yin"
        category = "隐"
    } else {
        type = "an"
        if title.contains("进行中") {
            inProgress = true
        }
        if let matched = anCategories.first(where: { title.contains($0) }) {
            category = matched
        } else {
            let cleaned = title
                .replacingOccurrences(of: "安 · ", with: "")
                .replacingOccurrences(of: "安·", with: "")
                .replacingOccurrences(of: " · 进行中", with: "")
                .trimmingCharacters(in: .whitespacesAndNewlines)
            if !cleaned.isEmpty {
                category = cleaned
            }
        }
    }

    return [
        "id": ev.eventIdentifier ?? UUID().uuidString,
        "title": title,
        "type": type,
        "category": category,
        "in_progress": inProgress,
        "start": startStr,
        "end": endStr,
        "duration_min": type == "yin" ? 0 : (inProgress ? max(0, Int(round(Date().timeIntervalSince(ev.startDate) / 60.0))) : durationMin),
        "notes": ev.notes ?? ""
    ]
}

func findActiveEvent(store: EKEventStore, calendar: EKCalendar) -> EKEvent? {
    let now = Date()
    let start = Calendar.current.date(byAdding: .hour, value: -24, to: now) ?? now
    let end = Calendar.current.date(byAdding: .hour, value: 1, to: now) ?? now
    let pred = store.predicateForEvents(withStart: start, end: end, calendars: [calendar])
    let events = store.events(matching: pred)
    return events.reversed().first { ($0.title ?? "").contains("进行中") }
}

func argValue(_ args: [String], flag: String) -> String? {
    if let idx = args.firstIndex(of: flag), idx + 1 < args.count {
        return args[idx + 1]
    }
    return nil
}

// MARK: - Main CLI

let args = Array(CommandLine.arguments.dropFirst())
guard let cmd = args.first else {
    JsonOutput.fail("用法: anyin-cal <ensure|list|add-yin|start-an|end-an|add-an|delete|reminders-list|reminders-sync>")
}

let store = EKEventStore()

if cmd == "reminders-list" || cmd == "reminders-sync" {
    guard requestReminderAccess(store: store) else {
        JsonOutput.fail("无提醒事项访问权限，请在「系统设置 → 隐私与安全性 → 提醒事项」中授权。")
    }

    if cmd == "reminders-list" {
        guard let list = findReminderList(store: store) else {
            JsonOutput.printJSON(["ok": true, "reminders": []])
            exit(0)
        }
        let sem = DispatchSemaphore(value: 0)
        var items: [[String: Any]] = []
        let pred = store.predicateForReminders(in: [list])
        store.fetchReminders(matching: pred) { reminders in
            for r in (reminders ?? []) where !r.isCompleted {
                var hour = 7
                var minute = 0
                if let comps = r.dueDateComponents {
                    hour = comps.hour ?? 7
                    minute = comps.minute ?? 0
                }
                items.append([
                    "id": r.calendarItemIdentifier,
                    "title": r.title ?? "",
                    "time": String(format: "%02d:%02d", hour, minute),
                    "notes": r.notes ?? ""
                ])
            }
            sem.signal()
        }
        sem.wait()
        items.sort { ($0["time"] as? String ?? "") < ($1["time"] as? String ?? "") }
        JsonOutput.printJSON(["ok": true, "reminders": items])
        exit(0)
    }

    if cmd == "reminders-sync" {
        guard args.count >= 2,
              let data = args[1].data(using: .utf8),
              let specs = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else {
            JsonOutput.fail("reminders-sync 需要传入 JSON 数组")
        }
        let list = ensureReminderList(store: store)
        let sem = DispatchSemaphore(value: 0)
        var existing: [EKReminder] = []
        store.fetchReminders(matching: store.predicateForReminders(in: [list])) { rems in
            existing = rems ?? []
            sem.signal()
        }
        sem.wait()

        // Clear previous uncompleted anchor reminders in 安隐 list
        for r in existing where !r.isCompleted {
            try? store.remove(r, commit: false)
        }

        let cal = Calendar.current
        let today = cal.dateComponents([.year, .month, .day], from: Date())
        for spec in specs {
            let enabled = (spec["enabled"] as? Bool) ?? true
            if !enabled { continue }
            let title = (spec["title"] as? String) ?? "安隐"
            let timeStr = (spec["time"] as? String) ?? "07:00"
            let parts = timeStr.split(separator: ":")
            let h = parts.count > 0 ? (Int(parts[0]) ?? 7) : 7
            let m = parts.count > 1 ? (Int(parts[1]) ?? 0) : 0

            let rem = EKReminder(eventStore: store)
            rem.calendar = list
            rem.title = title
            rem.notes = "安隐节律提醒"

            var comps = DateComponents()
            comps.year = today.year
            comps.month = today.month
            comps.day = today.day
            comps.hour = h
            comps.minute = m
            rem.dueDateComponents = comps

            if let alarmDate = cal.date(from: comps) {
                rem.addAlarm(EKAlarm(absoluteDate: alarmDate))
            }
            rem.addRecurrenceRule(EKRecurrenceRule(recurrenceWith: .daily, interval: 1, end: nil))
            try? store.save(rem, commit: false)
        }
        do {
            try store.commit()
            JsonOutput.printJSON(["ok": true])
        } catch {
            JsonOutput.fail("保存提醒失败：\(error.localizedDescription)")
        }
        exit(0)
    }
}

guard requestCalendarAccess(store: store) else {
    JsonOutput.fail("无日历访问权限，请在「系统设置 → 隐私与安全性 → 日历」中授权。")
}

switch cmd {
case "ensure":
    let (cal, created) = ensureCalendar(store: store)
    JsonOutput.printJSON([
        "ok": true,
        "calendar": cal.title,
        "source": cal.source.title,
        "created": created
    ])

case "list":
    let (cal, _) = ensureCalendar(store: store)
    let ym = args.count >= 2 ? args[1] : ""
    let parts = ym.split(separator: "-")
    let now = Date()
    let sysCal = Calendar.current
    let year = parts.count == 2 ? (Int(parts[0]) ?? sysCal.component(.year, from: now)) : sysCal.component(.year, from: now)
    let month = parts.count == 2 ? (Int(parts[1]) ?? sysCal.component(.month, from: now)) : sysCal.component(.month, from: now)

    var startComps = DateComponents()
    startComps.year = year
    startComps.month = month
    startComps.day = 1
    guard let startDate = sysCal.date(from: startComps),
          let endDate = sysCal.date(byAdding: .month, value: 1, to: startDate) else {
        JsonOutput.fail("无效的月份格式，应为 YYYY-MM")
    }

    let pred = store.predicateForEvents(withStart: startDate, end: endDate, calendars: [cal])
    let events = store.events(matching: pred).sorted { $0.startDate < $1.startDate }
    let active = findActiveEvent(store: store, calendar: cal)

    var payload: [String: Any] = [
        "ok": true,
        "month": String(format: "%04d-%02d", year, month),
        "calendar": cal.title,
        "source": cal.source.title,
        "events": events.map { serializeEvent($0) }
    ]
    if let act = active {
        payload["active"] = serializeEvent(act)
    } else {
        payload["active"] = NSNull()
    }
    JsonOutput.printJSON(payload)

case "add-yin":
    let (cal, _) = ensureCalendar(store: store)
    let note = argValue(args, flag: "--note") ?? ""
    let startDate = argValue(args, flag: "--time").flatMap(parseISO) ?? Date()
    let ev = EKEvent(eventStore: store)
    ev.calendar = cal
    ev.title = "隐"
    ev.startDate = startDate
    ev.endDate = startDate.addingTimeInterval(60)
    if !note.isEmpty { ev.notes = note }
    do {
        try store.save(ev, span: .thisEvent, commit: true)
        JsonOutput.printJSON(["ok": true, "event": serializeEvent(ev)])
    } catch {
        JsonOutput.fail("写入「隐」失败：\(error.localizedDescription)")
    }

case "start-an":
    guard args.count >= 2 else { JsonOutput.fail("请指定项目，如：专注 / 深度 / 运动 / 静坐 / 唱诵 / 读经") }
    let category = args[1]
    let note = argValue(args, flag: "--note") ?? ""
    let (cal, _) = ensureCalendar(store: store)

    if let existing = findActiveEvent(store: store, calendar: cal) {
        JsonOutput.printJSON(["ok": true, "already_active": true, "event": serializeEvent(existing)])
        exit(0)
    }

    let now = Date()
    let ev = EKEvent(eventStore: store)
    ev.calendar = cal
    ev.title = "安 · \(category) · 进行中"
    ev.startDate = now
    ev.endDate = now.addingTimeInterval(60)
    if !note.isEmpty { ev.notes = note }
    do {
        try store.save(ev, span: .thisEvent, commit: true)
        JsonOutput.printJSON(["ok": true, "event": serializeEvent(ev)])
    } catch {
        JsonOutput.fail("开始「安」失败：\(error.localizedDescription)")
    }

case "end-an":
    let note = argValue(args, flag: "--note") ?? ""
    let (cal, _) = ensureCalendar(store: store)
    guard let active = findActiveEvent(store: store, calendar: cal) else {
        JsonOutput.fail("当前没有进行中的「安」记录")
    }
    let now = Date()
    let cleanedTitle = (active.title ?? "安 · 专注")
        .replacingOccurrences(of: " · 进行中", with: "")
        .replacingOccurrences(of: "·进行中", with: "")
        .trimmingCharacters(in: .whitespacesAndNewlines)
    active.title = cleanedTitle
    let endDate = now.timeIntervalSince(active.startDate) < 60 ? active.startDate.addingTimeInterval(60) : now
    active.endDate = endDate
    if !note.isEmpty {
        active.notes = note
    }
    do {
        try store.save(active, span: .thisEvent, commit: true)
        JsonOutput.printJSON(["ok": true, "event": serializeEvent(active)])
    } catch {
        JsonOutput.fail("结束「安」失败：\(error.localizedDescription)")
    }

case "add-an":
    guard args.count >= 4 else {
        JsonOutput.fail("用法: anyin-cal add-an <项目> <开始时间ISO> <时长分钟> [--note 备注]")
    }
    let category = args[1]
    guard let startDate = parseISO(args[2]) else { JsonOutput.fail("无法解析开始时间") }
    let minutes = max(1, Int(args[3]) ?? 30)
    let note = argValue(args, flag: "--note") ?? ""
    let (cal, _) = ensureCalendar(store: store)

    let ev = EKEvent(eventStore: store)
    ev.calendar = cal
    ev.title = "安 · \(category)"
    ev.startDate = startDate
    ev.endDate = startDate.addingTimeInterval(Double(minutes * 60))
    if !note.isEmpty { ev.notes = note }
    do {
        try store.save(ev, span: .thisEvent, commit: true)
        JsonOutput.printJSON(["ok": true, "event": serializeEvent(ev)])
    } catch {
        JsonOutput.fail("补记「安」失败：\(error.localizedDescription)")
    }

case "delete":
    guard args.count >= 2 else { JsonOutput.fail("请提供事件 ID") }
    let targetId = args[1]
    guard let ev = store.event(withIdentifier: targetId) else {
        JsonOutput.fail("未找到对应记录")
    }
    do {
        try store.remove(ev, span: .thisEvent, commit: true)
        JsonOutput.printJSON(["ok": true, "deleted": targetId])
    } catch {
        JsonOutput.fail("删除失败：\(error.localizedDescription)")
    }

default:
    JsonOutput.fail("未知子命令: \(cmd)")
}
