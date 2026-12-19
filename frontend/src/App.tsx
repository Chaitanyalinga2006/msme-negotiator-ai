import { useCallback, useEffect, useState } from "react";
import { api, setWorkspaceCredentials } from "./api/client";
import { Layout } from "./components/Layout";
import { CounterofferEnginePage } from "./pages/CounterofferEnginePage";
import { DashboardPage } from "./pages/DashboardPage";
import { DealsPage } from "./pages/DealsPage";
import { DemoPage } from "./pages/DemoPage";
import { MemoryAnalyticsPage } from "./pages/MemoryAnalyticsPage";
import { NegotiationWorkspacePage } from "./pages/NegotiationWorkspacePage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SuppliersPage } from "./pages/SuppliersPage";
import type {
  AppTab,
  Business,
  DashboardData,
  Deal,
  Supplier,
  SystemDiagnostics,
} from "./types";

export function App() {
  const [activeTab, setActiveTab] = useState<AppTab>("dashboard");
  const [diagnostics, setDiagnostics] = useState<SystemDiagnostics | null>(null);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [activeBusiness, setActiveBusiness] = useState<Business | null>(null);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [deals, setDeals] = useState<Deal[]>([]);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  const loadHealth = useCallback(async () => {
    try {
      const h = await api.getHealth();
      setDiagnostics(h);
    } catch {
      // ignore
    }
  }, []);

  const loadWorkspaceData = useCallback(async (biz: Business) => {
    setWorkspaceCredentials({ businessId: biz.id, workspaceKey: biz.workspace_key });
    setLoading(true);
    try {
      const [sups, dls, dash] = await Promise.all([
        api.listSuppliers(),
        api.listDeals(),
        api.getDashboard(),
      ]);
      setSuppliers(sups);
      setDeals(dls);
      setDashboard(dash);
    } finally {
      setLoading(false);
    }
  }, []);

  const bootstrap = useCallback(async () => {
    setLoading(true);
    await loadHealth();
    try {
      let bizList = await api.listBusinesses();
      if (bizList.length === 0) {
        await api.setupDemo();
        bizList = await api.listBusinesses();
      }
      setBusinesses(bizList);
      const current =
        (activeBusiness && bizList.find((b) => b.id === activeBusiness.id)) || bizList[0] || null;
      setActiveBusiness(current);
      if (current) {
        await loadWorkspaceData(current);
      }
    } finally {
      setLoading(false);
    }
  }, [activeBusiness?.id, loadHealth, loadWorkspaceData]);

  useEffect(() => {
    bootstrap();
  }, []);

  const handleSelectBusiness = async (biz: Business) => {
    setActiveBusiness(biz);
    await loadWorkspaceData(biz);
  };

  const refreshActiveWorkspace = async () => {
    const bizList = await api.listBusinesses();
    setBusinesses(bizList);
    const target =
      (activeBusiness && bizList.find((b) => b.id === activeBusiness.id)) || bizList[0] || null;
    if (target) {
      setActiveBusiness(target);
      await loadWorkspaceData(target);
    }
    await loadHealth();
  };

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      businesses={businesses}
      activeBusiness={activeBusiness}
      onSelectBusiness={handleSelectBusiness}
      diagnostics={diagnostics}
    >
      {activeTab === "dashboard" && (
        <DashboardPage
          data={dashboard}
          diagnostics={diagnostics}
          loading={loading}
          onNavigate={setActiveTab}
        />
      )}
      {activeTab === "demo" && <DemoPage onWorkspaceActivated={refreshActiveWorkspace} />}
      {activeTab === "negotiate" && (
        <NegotiationWorkspacePage
          business={activeBusiness}
          suppliers={suppliers}
          onDealUpdated={refreshActiveWorkspace}
        />
      )}
      {activeTab === "counteroffer" && (
        <CounterofferEnginePage business={activeBusiness} suppliers={suppliers} />
      )}
      {activeTab === "suppliers" && (
        <SuppliersPage suppliers={suppliers} onChanged={refreshActiveWorkspace} />
      )}
      {activeTab === "deals" && (
        <DealsPage business={activeBusiness} deals={deals} onChanged={refreshActiveWorkspace} />
      )}
      {activeTab === "memory" && <MemoryAnalyticsPage business={activeBusiness} />}
      {activeTab === "reports" && <ReportsPage business={activeBusiness} data={dashboard} />}
      {activeTab === "settings" && (
        <SettingsPage
          business={activeBusiness}
          diagnostics={diagnostics}
          onBusinessCreated={async (b) => {
            const list = await api.listBusinesses();
            setBusinesses(list);
            setActiveBusiness(b);
            await loadWorkspaceData(b);
          }}
          onBusinessUpdated={async (b) => {
            setActiveBusiness(b);
            await refreshActiveWorkspace();
          }}
          onRefreshHealth={loadHealth}
        />
      )}
    </Layout>
  );
}

export default App;
