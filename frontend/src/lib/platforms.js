import { FaTelegram, FaWhatsapp, FaFacebookF, FaInstagram } from "react-icons/fa";

export const PLATFORMS = {
  telegram: { label: "Telegram", icon: FaTelegram, color: "#229ED9", method: "instant" },
  whatsapp: { label: "WhatsApp", icon: FaWhatsapp, color: "#25D366", method: "manual" },
  facebook: { label: "Facebook", icon: FaFacebookF, color: "#1877F2", method: "manual" },
  instagram: { label: "Instagram", icon: FaInstagram, color: "#E4405F", method: "manual" },
};

export const PLATFORM_KEYS = Object.keys(PLATFORMS);

export function fmtINR(n) {
  return "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
}
export function fmtUSD(n) {
  return "$" + Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
