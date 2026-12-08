// The page's words for what the API names in English. A preset or voice of the company's own is shown by its own name.

export const LANGUAGES = {
  'th-TH': { name: 'ไทย', example: 'ขอเชิญพนักงานทุกคนประชุม วันที่ 1 ธ.ค. 2569 เวลา 14:30 น. ที่ห้องประชุมใหญ่ ชั้น 2' },
  'en-US': { name: 'อังกฤษ', example: 'All staff are invited to a meeting on 1 Dec 2026 at 14:30, in the main meeting room on the 2nd floor.' },
};

export const PRESETS = {
  'formal-announcement': { name: 'ประกาศทางการ', help: 'อ่านช้าและชัด เว้นจังหวะนานขึ้น ภาษาไทยลงท้ายด้วยครับหรือค่ะตามเสียงผู้อ่าน' },
  reminder: { name: 'แจ้งเตือน', help: 'เช่น ใกล้ถึงเวลาประชุม' },
  emergency: { name: 'เหตุฉุกเฉิน', help: 'เช่น ไฟไหม้หรืออพยพ ควรให้เจ้าของภาษาฟังก่อนใช้จริง' },
  friendly: { name: 'ทักทาย', help: 'เสียงสดใส เร็วกว่าปกติเล็กน้อย' },
  'read-aloud': { name: 'อ่านให้ฟัง', help: 'อ่านข้อความทั่วไปด้วยความเร็วปกติ' },
};

const CHARACTERS = {
  'th-male-1': 'หนักแน่น',
  'th-female-1': 'สุภาพ ชัดเจน',
  'th-female-2': 'สดใส',
  'th-female-3': 'สร้างเสียงได้เร็วที่สุด',
};

// "หญิง 2 (สดใส)": numbered within the language's voices of that gender.
export function voiceLabel(voice, voices) {
  const same = voices.filter((other) => other.language === voice.language && other.gender === voice.gender);
  const known = /^[a-z]{2}-(fe)?male-\d+$/.test(voice.name);
  const name = known ? `${voice.gender === 'female' ? 'หญิง' : 'ชาย'} ${same.indexOf(voice) + 1}` : voice.name;
  return CHARACTERS[voice.name] ? `${name} (${CHARACTERS[voice.name]})` : name;
}

export const NOT_APPLIED = { pitch: 'ระดับเสียงสูงต่ำ', thenLanguage: 'การอ่านภาษาที่สอง' };

const LOGIN_ERRORS = {
  INVALID_CREDENTIALS: 'ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง ตรวจแล้วลองอีกครั้ง',
  ACCOUNT_LOCKED: 'เข้าสู่ระบบผิดหลายครั้งเกินไป ลองใหม่ได้หลัง {time}',
  TOO_MANY_LOGIN_ATTEMPTS: 'มีการเข้าสู่ระบบผิดจากเครือข่ายนี้หลายครั้งเกินไป ลองใหม่ได้หลัง {time}',
  ACCOUNT_DISABLED: 'บัญชีนี้ถูกปิดการใช้งาน ติดต่อผู้ดูแลบริษัท',
  ACCOUNT_NOT_YET_ACTIVE: 'บัญชีนี้ยังไม่ถึงวันเริ่มใช้งาน ติดต่อผู้ดูแลบริษัท',
  ACCOUNT_EXPIRED: 'บัญชีนี้หมดอายุแล้ว ติดต่อผู้ดูแลบริษัท',
  PASSWORD_CHANGE_REQUIRED: 'ต้องตั้งรหัสผ่านใหม่ก่อน ตั้งในโปรแกรมอื่นของบริษัท แล้วกลับมาเข้าสู่ระบบที่นี่',
  SSO_ONLY: 'บริษัทใช้การเข้าสู่ระบบผ่าน Keycloak ซึ่งหน้านี้ยังไม่รองรับ แจ้งผู้ดูแลระบบ',
  NOT_SET: 'ยังไม่ได้ตั้งที่อยู่ของระบบเข้าสู่ระบบ แจ้งผู้ดูแลระบบให้ตั้งค่า Auth__BaseUrl',
  UNREACHABLE: 'ติดต่อระบบเข้าสู่ระบบไม่ได้ ตรวจอินเทอร์เน็ตแล้วลองอีกครั้ง ถ้ายังไม่ได้ แจ้งผู้ดูแลระบบให้ตรวจว่า Core.Users เปิดอยู่และอนุญาตที่อยู่ของหน้านี้แล้ว',
};

export function loginError(code, args = {}) {
  const when = new Date(args.lockedUntil ?? args.retryAt ?? NaN);
  const time = Number.isNaN(when.getTime()) ? 'สักครู่' : when.toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' }) + ' น.';
  return (LOGIN_ERRORS[code] ?? 'เข้าสู่ระบบไม่สำเร็จ ลองอีกครั้ง ถ้ายังไม่ได้ แจ้งผู้ดูแลระบบ').replace('{time}', time);
}

// What went wrong, and what to do about it.
export function speechProblem(code, language, args = {}) {
  if (code === 'SPEECH_UNREADABLE') {
    const how = language === 'th-TH'
      ? 'เขียนคำนี้เป็นอักษรไทย หรืออักษรอังกฤษที่ไม่มีวรรณยุกต์ แล้วลองอีกครั้ง'
      : 'เขียนคำนี้ด้วยอักษรของภาษาที่เลือก ชื่อคนไทยให้เขียนด้วยอักษรอังกฤษ แล้วลองอีกครั้ง';
    // No browser voice: it might leave the same words out.
    return { title: 'มีคำที่เสียงนี้อ่านไม่ได้', text: `${(args.words ?? []).map((word) => `“${word}”`).join(', ')} · ${how}` };
  }
  if (code === 'SPEECH_UNAVAILABLE') {
    return { title: 'บริการอ่านข้อความนี้ไม่ได้', text: 'ลองอีกครั้ง ถ้ายังไม่ได้ แจ้งผู้ดูแลระบบ', browser: true };
  }
  if (code === 'NO_ENGLISH') return { title: 'ยังไม่มีข้อความภาษาอังกฤษ', text: 'พิมพ์ข้อความภาษาอังกฤษ หรือเอาเครื่องหมายถูกออกจาก “อ่านภาษาอังกฤษต่อ”' };
  if (code === 'TOO_LONG') return { title: 'เสียงยาวเกิน 10 นาที', text: 'ลดจำนวนรอบหรือแบ่งข้อความ แล้วลองอีกครั้ง' };
  if (code === 'SPEECH_NOTHING_TO_SAY') return { title: 'ไม่มีคำให้อ่าน', text: 'พิมพ์คำหรือตัวเลขอย่างน้อยหนึ่งตัว' };
  if (code === 'VALIDATION_FAILED') return { title: 'ข้อความหรือค่าที่ตั้งไม่ถูกต้อง', text: 'ข้อความต้องยาว 1 ถึง 5,000 ตัวอักษร แก้แล้วลองอีกครั้ง' };
  if (code === 'INCOMPLETE') return { title: 'เสียงมาไม่ครบ', text: 'กดฟังเสียงอีกครั้ง หรือฟังด้วยเสียงของเบราว์เซอร์', browser: true };
  if (code === 'UNREACHABLE') return { title: 'ติดต่อบริการเสียงไม่ได้', text: 'ตรวจว่าบริการยังเปิดอยู่ แล้วลองอีกครั้ง', browser: true };
  return { title: 'สร้างเสียงไม่สำเร็จ', text: `ลองอีกครั้ง ถ้ายังไม่ได้ แจ้งผู้ดูแลระบบพร้อมรหัส ${code}`, browser: true };
}
