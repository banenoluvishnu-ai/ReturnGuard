import "@fontsource-variable/inter";
import "./styles.css";
export const metadata = {
  title: "ReturnGuard · Returns desk",
  description: "Review returns and follow the reasoning behind each refund.",
};
export default function Layout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
