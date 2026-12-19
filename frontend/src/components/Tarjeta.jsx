import { createElement } from "react";

export function Tarjeta({ children, as: Element = "section", className = "", ...props }) {
  return createElement(Element, { className: `surface ${className}`.trim(), ...props }, children);
}
