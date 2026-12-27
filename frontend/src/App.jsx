import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Overview from "./pages/Overview";
import Workloads from "./pages/Workloads";
import Diagnostics from "./pages/Diagnostics";
import AIAnalysis from "./pages/AIAnalysis";
import YamlRecommendations from "./pages/YamlRecommendations";
import ApprovalCenter from "./pages/ApprovalCenter";
import Verification from "./pages/Verification";
import History from "./pages/History";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/workloads" element={<Workloads />} />
        <Route path="/diagnostics" element={<Diagnostics />} />
        <Route path="/ai-analysis" element={<AIAnalysis />} />
        <Route path="/yaml" element={<YamlRecommendations />} />
        <Route path="/approvals" element={<ApprovalCenter />} />
        <Route path="/verification" element={<Verification />} />
        <Route path="/history" element={<History />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
