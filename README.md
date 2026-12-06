# agentic-ready-pilot

Repo นำร่องของ AI Office สำหรับ 4 pattern ที่หยิบมาจาก
[bachkukkik/template-agentic-ready-repo](https://github.com/bachkukkik/template-agentic-ready-repo)
(Apache-2.0, รีวิวที่ `18694c5`) — หยิบแนวคิด ไม่ได้ copy โค้ด

| Pattern | อยู่ที่ไหน | Check |
|---|---|---|
| กติกา agent ไฟล์เดียว | `AGENTS.md` + symlink `CLAUDE.md`, `.github/copilot-instructions.md` | `symlinks_ok` · `size_budget` · `no_phantom_skills` |
| evidence เพิ่มได้อย่างเดียว | `evidence/<date>-<slug>/` + `MANIFEST.sha256` (path relative) | `evidence_append_only` · `manifest_ok` · `manifest_relative` |
| ตัวตรวจแก้ตัวเองไม่ได้ | CI โหลด `scripts/ci/checks.py` จาก base commit | `checker_from_base` |
| verdict ผูกกับ SHA | `docs/VERDICTS.md` · `docs/reports/` | `verdict_header` · `stale_flag` · `stale_sha` |
| GitHub Actions ปลอดภัยขั้นต่ำ | `.github/workflows/ci.yml` · `.github/dependabot.yml` | `pins_sha` · `zizmor_clean` · `secret_scan` |

PRD: `claude/prd/agentic-ready-pilot-PRD.md` ในโปรเจกต์ AI Office

## รัน
```bash
python3 -m unittest discover -s tests -v
python3 scripts/ci/checks.py all --base origin/main
python3 scripts/ci/checks.py evidence_append_only --base origin/main   # check เดียว
```
ต้องใช้ Python 3.10+ และ git · `zizmor_clean` ต้องมี `zizmor==1.33.1` (CI ติดตั้งให้;
ในเครื่องถ้าไม่มีจะขึ้น SKIP)

## ประตู merge
repo นี้เป็น private บนแพ็กเกจ Free → ตั้ง ruleset ไม่ได้ → CI แดงไม่บล็อก merge
จึงใช้ **ประตู A** (กระบวนการ) ตาม `AGENTS.md`: แดง = REVISE · merge เฉพาะเขียว +
verdict PASS บน SHA เดียวกัน · บันทึกทุก merge ใน `evidence/`

## ข้อจำกัดที่รู้แล้ว
- PR ที่แก้ `.github/workflows/ci.yml` เปลี่ยนสิ่งที่ CI รันได้ — `checker_from_base`
  เป็นแค่การตรวจข้อความใน workflow จึงกันไม่ได้จริง · checker แจ้ง NOTICE และ
  `AGENTS.md` กำหนดให้ Owner อนุมัติ PR แบบนี้เอง (กันได้จริงด้วย ruleset/GitHub Pro)
- base ที่ไม่มี checker ใช้ checker ของ PR ได้**เฉพาะ** commit แรกของ repo
  (`BOOTSTRAP_BASE` ใน `ci.yml`) · base อื่นที่ไม่มี checker หรือหา commit ไม่เจอ
  (เช่น force-push) → CI แดง
- `secret_scan` ข้ามไฟล์ที่มี NUL byte (เช่น UTF-16) และไฟล์ใหญ่กว่า 1 MB
- รายงานที่ merge แบบ squash/rebase จะขึ้น STALE (แค่แจ้ง ไม่แดง) → ใช้ merge commit
