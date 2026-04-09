import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import AivosAboutPage from "./pages/AivosAboutPage";
import DashboardPage from "./pages/DashboardPage";
import MonitoringPage from "./pages/MonitoringPage";
import SystemPage from "./pages/SystemPage";
import EventSearchPage from "./pages/EventSearchPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/about"         element={<AivosAboutPage />} />
        <Route path="/"              element={<DashboardPage />} />
        <Route path="/monitoring"    element={<MonitoringPage />} />
        <Route path="/events"        element={<EventSearchPage />} />
        <Route path="/system"        element={<SystemPage />} />
        {/* 이전 경로 호환 */}
        <Route path="/analysis-jobs" element={<Navigate to="/monitoring" replace />} />
        <Route path="/video-sources" element={<Navigate to="/monitoring" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
