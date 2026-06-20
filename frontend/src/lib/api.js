import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API,
  withCredentials: true,
});

export const fileToBase64 = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      // strip "data:...;base64," prefix
      const result = reader.result;
      const idx = result.indexOf("base64,");
      resolve(idx >= 0 ? result.slice(idx + 7) : result);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });

export const downloadBase64 = (b64, fileName, fileType) => {
  const link = document.createElement("a");
  link.href = `data:${fileType};base64,${b64}`;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
};

export const ROLES = {
  admin: { label: "Admin", color: "text-blue-400 bg-blue-500/10 border-blue-500/30" },
  hod: { label: "HOD / Account", color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30" },
  executive: { label: "Executive", color: "text-amber-400 bg-amber-500/10 border-amber-500/30" },
  non_executive: { label: "Non-Executive", color: "text-rose-400 bg-rose-500/10 border-rose-500/30" },
};
