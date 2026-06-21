import { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Empty,
  Input,
  Space,
  Spin,
  Typography,
} from "antd";
import ShowCard from "../components/ShowCard";
import ShowDetail, { type ProjectDetail } from "./ShowDetail";
import type { AuthStatus } from "./Login";

const { Paragraph, Text, Title } = Typography;

interface Props {
  enginePort: number | null;
  authStatus: AuthStatus;
}

function ShowsPage({ enginePort, authStatus }: Props) {
  const [keyword, setKeyword] = useState("");
  const [projects, setProjects] = useState<ProjectDetail[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [loadingDetail, setLoadingDetail] = useState<number | null>(null);

  const baseUrl = enginePort ? `http://127.0.0.1:${enginePort}` : null;
  const selectedProject =
    projects.find((project) => project.id === selectedProjectId) ?? null;

  const handleSearch = async () => {
    if (!baseUrl) {
      setError("当前未连接 Python 引擎");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const query = new URLSearchParams();
      if (keyword.trim().length > 0) {
        if (/^\d+$/.test(keyword.trim())) {
          query.set("project_id", keyword.trim());
        } else {
          query.set("keyword", keyword.trim());
        }
      }

      const response = await fetch(`${baseUrl}/api/shows/list?${query.toString()}`);
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "获取演出失败");
      }

      setProjects(data);
      setSelectedProjectId(data[0]?.screens.length ? data[0].id : null);
      if (data.length === 0) {
        setError("未找到匹配演出，请尝试更换关键词或直接输入 project_id");
      }
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "获取演出失败";
      setProjects([]);
      setSelectedProjectId(null);
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectProject = async (project: ProjectDetail) => {
    setSelectedProjectId(project.id);
    if (project.screens.length > 0 || !baseUrl) {
      return;
    }

    setLoadingDetail(project.id);
    try {
      const response = await fetch(`${baseUrl}/api/shows/${project.id}`);
      const detail: ProjectDetail = await response.json();
      if (!response.ok) {
        throw new Error("加载详情失败");
      }
      setProjects((previous) =>
        previous.map((item) => (item.id === project.id ? detail : item)),
      );
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "加载详情失败";
      setError(message);
    } finally {
      setLoadingDetail(null);
    }
  };

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Title level={4}>演出浏览器</Title>
        <Paragraph type="secondary" style={{ marginBottom: 0 }}>
          支持通过 project_id 直达详情，也支持关键词搜索演出摘要。点击卡片后会自动加载完整场次与票档信息。
        </Paragraph>
      </div>

      {!authStatus.logged_in ? (
        <Alert type="warning" showIcon message="请先登录后再浏览演出" />
      ) : null}

      <Space.Compact style={{ width: "100%" }}>
        <Input
          value={keyword}
          placeholder="输入 project_id 或关键词"
          onChange={(event) => setKeyword(event.target.value)}
          onPressEnter={() => void handleSearch()}
        />
        <Button type="primary" loading={loading} onClick={() => void handleSearch()}>
          查询
        </Button>
      </Space.Compact>

      {error ? <Alert type="info" showIcon message={error} /> : null}

      {loading ? (
        <div style={{ padding: "48px 0", textAlign: "center" }}>
          <Spin size="large" />
        </div>
      ) : null}

      {!loading && projects.length > 0 ? (
        <div className="shows-layout">
          <div className="shows-results">
            {projects.map((project) => (
              <ShowCard
                key={project.id}
                project={project}
                active={project.id === selectedProjectId}
                onClick={() => void handleSelectProject(project)}
              />
            ))}
          </div>

          <div className="shows-detail-panel">
            {loadingDetail !== null ? (
              <Card>
                <div style={{ padding: 48, textAlign: "center" }}>
                  <Spin size="large" />
                  <div style={{ marginTop: 16 }}>
                    <Text type="secondary">正在加载演出详情...</Text>
                  </div>
                </div>
              </Card>
            ) : selectedProject ? (
              <ShowDetail enginePort={enginePort} project={selectedProject} />
            ) : (
              <Card>
                <Empty description="点击左侧演出卡片查看详情" />
              </Card>
            )}
          </div>
        </div>
      ) : null}

      {!loading && projects.length === 0 && !error ? (
        <Empty description="输入 project_id 后可查看演出详情" />
      ) : null}

    </Space>
  );
}

export default ShowsPage;
