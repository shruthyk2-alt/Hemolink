import { api } from '../api/client';

export async function downloadCertificateFile(userName = 'Donor') {
  const htmlStr = await api.getCertificateHtml();
  const blob = new Blob([htmlStr], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `HEMOLINK_Certificate_${String(userName).replace(/\s+/g, '_')}.html`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 100);
}

export async function openPrintCertificateWindow() {
  const htmlStr = await api.getCertificateHtml();
  const win = window.open('', '_blank');
  if (!win) {
    throw new Error('Please allow pop-ups to print or save your certificate as PDF.');
  }
  win.document.write(htmlStr);
  win.document.close();
  setTimeout(() => win.print(), 300);
}
