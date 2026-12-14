# Roblox Presence Monitor (Discord Bot)

## 1) สร้างบอท
1. ไปที่ https://discord.com/developers/applications → New Application
2. แท็บ **Bot** → Reset Token → คัดลอกไว้ (ห้ามแชร์)
3. แท็บ **OAuth2 → URL Generator** ติ๊ก scope `bot` + `applications.commands`
   สิทธิ์: View Channels, Send Messages, Embed Links (permissions = `19456`)
4. เปิด URL ที่ได้ เพื่อเชิญบอทเข้าเซิร์ฟเวอร์

## 2) Railway
- Variables: `DISCORD_BOT_TOKEN` = โทเคนบอท, `DATA_DIR` = `/data`
- เพิ่ม **Volume** แล้ว mount ที่ `/data` (ไม่งั้นข้อมูลหายตอน redeploy)
- Start command: `python bot.py`

## 3) ใช้งาน
- ในห้องจัดการ พิมพ์ `/panel` ครั้งเดียว บอทจะโพสต์แผงควบคุมถาวร
- กด **📢 ตั้งห้องแจ้งเตือน** เลือกห้องแจ้งเตือนแยก แล้วกด **🧪 ทดสอบ**
- กด **➕ เพิ่มบัญชี** กรอกชื่อเล่น + username หรือ User ID

ปุ่มเพิ่ม/แก้ไข/ลบ/ตั้งค่า ใช้ได้เฉพาะคนที่มีสิทธิ์ Manage Server
(เพิ่มคนอื่นได้ด้วย `ADMIN_USER_IDS=id1,id2`) ส่วนปุ่มดูบัญชีทุกคนกดได้

## พฤติกรรมแจ้งเตือน
- เช็คทุก 60 วินาที (ปรับด้วย `CHECK_INTERVAL` ขั้นต่ำ 30)
- สถานะไม่เปลี่ยน = ไม่ส่งอะไร
- หลุดออฟไลน์ = เช็คซ้ำใน 10 วินาที ถ้ายังออฟไลน์ถึงแจ้ง + tag เจ้าของ
- ออนไลน์/เข้าเกม = ส่งเงียบ ไม่ tag
- เช็คไม่ได้ติดกัน 3 รอบ = แจ้งว่าบอทมีปัญหา และแจ้งอีกครั้งเมื่อกลับมาปกติ
