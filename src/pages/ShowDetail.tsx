import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Empty,
  Input,
  List,
  Select,
  Space,
  Tag,
  Typography,
  message,
} from "antd";

const { Paragraph, Text, Title } = Typography;

export interface TicketInfo {
  id: number;
  desc: string;
  price: number;
  price_yuan: number;
  sale_flag: string;
  clickable: boolean;
  sale_start?: string | null;
  sale_end?: string | null;
  privilege_type?: string | null;
}

export interface ScreenInfo {
  id: number;
  name: string;
  tickets: TicketInfo[];
  sale_flag: string;
  sale_start?: string | null;
}

export interface ProjectDetail {
  id: number;
  name: string;
  cover: string;
  venue: string;
  city: string;
  sale_time?: string | null;
  sale_flag?: string;
  price_low?: number | null;
  price_high?: number | null;
  start_time?: string | null;
  end_time?: string | null;
  screens: ScreenInfo[];
}

export interface BuyerInfo {
  id: number;
  name: string;
  tel: string;
  id_type: number;
  personal_id: string;
}

interface Props {
  enginePort: number | null;
  project: ProjectDetail;
}

function statusColor(text: string) {
  if (text.includes("可售") || text.includes("预售")) {
    return "success";
  }
  if (text.includes("售罄") || text.includes("停售")) {
    return "error";
  }
  if (text.includes("未开售")) {
    return "processing";
  }
  return "default";
}

function ShowDetail({ enginePort, project }: Props) {
  const [buyers, setBuyers] = useState<BuyerInfo[]>([]);
  const [selectedScreenId, setSelectedScreenId] = useState<number | null>(
    project.screens[0]?.id ?? null,
  );
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);
  const [selectedBuyerIds, setSelectedBuyerIds] = useState<number[]>([]);
  const [contactTel, setContactTel] = useState("");
  const [loadingBuyers, setLoadingBuyers] = useState(false);
  const [saving, setSaving] = useState(false);
  const [apiMessage, contextHolder] = message.useMessage();

  const baseUrl = enginePort ? `http://127.0.0.1:${enginePort}` : null;
  const imageSrc =
    project.cover && enginePort
      ? `http://127.0.0.1:${enginePort}/api/proxy/image?url=${encodeURIComponent(project.cover)}`
      : project.cover;

  const currentScreen = useMemo(
    () =>
      project.screens.find((screen) => screen.id === selectedScreenId) ??
      project.screens[0] ??
      null,
    [project.screens, selectedScreenId],
  );
  const firstSelectedBuyer = buyers.find((buyer) => selectedBuyerIds.includes(buyer.id)) ?? null;

  useEffect(() => {
    if (!currentScreen) {
      setSelectedTicketId(null);
      return;
    }

    const preferred = currentScreen.tickets.find((ticket) => ticket.clickable);
    setSelectedTicketId(preferred?.id ?? currentScreen.tickets[0]?.id ?? null);
  }, [currentScreen]);

  useEffect(() => {
    if (!baseUrl) {
      return;
    }

    let cancelled = false;

    const loadBuyers = async () => {
      setLoadingBuyers(true);
      try {
        const response = await fetch(`${baseUrl}/api/shows/buyers`);
        if (!response.ok) {
          throw new Error("获取购票人失败");
        }
        const data: BuyerInfo[] = await response.json();
        if (!cancelled) {
          setBuyers(data);
          setSelectedBuyerIds(data[0]?.id ? [data[0].id] : []);
        }
      } catch {
        if (!cancelled) {
          setBuyers([]);
        }
      } finally {
        if (!cancelled) {
          setLoadingBuyers(false);
        }
      }
    };

    void loadBuyers();

    return () => {
      cancelled = true;
    };
  }, [baseUrl, project.id]);

  const handleSave = async () => {
    if (!baseUrl || !currentScreen || selectedTicketId === null) {
      return;
    }

    const selectedTicket = currentScreen.tickets.find((ticket) => ticket.id === selectedTicketId);

    setSaving(true);
    try {
      const response = await fetch(`${baseUrl}/api/shows/select`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: project.id,
          screen_id: currentScreen.id,
          sku_id: selectedTicketId,
          pay_money: selectedTicket?.price ?? 0,
          count: selectedBuyerIds.length || 1,
          sale_time:
            selectedTicket?.sale_start ??
            currentScreen.sale_start ??
            project.sale_time ??
            null,
          buyer_ids: selectedBuyerIds,
          buyer_id: selectedBuyerIds[0] ?? null,
          contact_tel: contactTel || null,
        }),
      });

      if (!response.ok) {
        throw new Error("保存失败");
      }

      await apiMessage.success("已保存项目、场次和票档配置，可进入抢票准备");
    } catch {
      await apiMessage.error("保存失败，请检查引擎连接和登录状态");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      {contextHolder}
      <Space direction="vertical" size="large" style={{ width: "100%" }}>
        <Card>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "minmax(140px, 200px) 1fr",
              gap: 20,
              alignItems: "start",
            }}
          >
            {imageSrc ? (
              <img
                src={imageSrc}
                alt={project.name}
                style={{ width: "100%", borderRadius: 8, objectFit: "cover" }}
              />
            ) : (
              <div
                style={{
                  minHeight: 180,
                  borderRadius: 8,
                  background: "linear-gradient(135deg, #fff1f5 0%, #e6f7ff 100%)",
                }}
              />
            )}
            <div>
              <Title level={5} style={{ margin: "0 0 12px 0", wordBreak: "break-word" }}>
                {project.name}
              </Title>
              <Descriptions
                bordered
                column={1}
                size="small"
                items={[
                  { key: "venue", label: "场馆", children: project.venue || "-" },
                  { key: "city", label: "城市", children: project.city || "-" },
                  {
                    key: "sale_time",
                    label: "开售时间",
                    children: project.sale_time || "待公布",
                  },
                  {
                    key: "sale_flag",
                    label: "售卖状态",
                    children: (
                      <Tag color={statusColor(project.sale_flag || "待查询")}>
                        {project.sale_flag || "待查询"}
                      </Tag>
                    ),
                  },
                  {
                    key: "screen_count",
                    label: "场次数量",
                    children: `${project.screens.length}`,
                  },
                ]}
              />
            </div>
          </div>
        </Card>

        {project.screens.length === 0 ? (
          <Empty description="当前演出暂无可解析的场次数据" />
        ) : (
          <Card title="票档选择">
            <Space direction="vertical" size="large" style={{ width: "100%" }}>
              <div>
                <Text strong>场次</Text>
                <Select
                  style={{ width: "100%", marginTop: 8 }}
                  value={currentScreen?.id}
                  options={project.screens.map((screen) => ({
                    value: screen.id,
                    label: `${screen.name} · ${screen.sale_flag}${screen.sale_start ? ` · ${screen.sale_start}` : ""}`,
                  }))}
                  onChange={(value) => setSelectedScreenId(value)}
                />
              </div>

              <div>
                <Text strong>票档</Text>
                <List
                  style={{ marginTop: 12 }}
                  split={false}
                  dataSource={currentScreen?.tickets ?? []}
                  renderItem={(ticket) => (
                    <List.Item
                      style={{
                        padding: "12px 16px",
                        borderRadius: 8,
                        marginBottom: 8,
                        background:
                          selectedTicketId === ticket.id
                            ? "rgba(251, 114, 153, 0.06)"
                            : undefined,
                        border:
                          selectedTicketId === ticket.id
                            ? "1px solid #FB7299"
                            : "1px solid #f0f0f0",
                        cursor: "pointer",
                      }}
                      onClick={() => setSelectedTicketId(ticket.id)}
                      actions={[
                        <Button
                          key="select"
                          type={selectedTicketId === ticket.id ? "primary" : "default"}
                          onClick={(event) => {
                            event.stopPropagation();
                            setSelectedTicketId(ticket.id);
                          }}
                        >
                          {selectedTicketId === ticket.id
                            ? "已选择"
                            : ticket.clickable
                              ? "选择"
                              : "选择(待开售)"}
                        </Button>,
                      ]}
                    >
                      <List.Item.Meta
                        title={
                          <Space>
                            <span>{ticket.desc}</span>
                            <Tag color={statusColor(ticket.sale_flag)}>
                              {ticket.sale_flag}
                            </Tag>
                            {ticket.privilege_type ? (
                              <Tag color="purple">{ticket.privilege_type}</Tag>
                            ) : null}
                          </Space>
                        }
                        description={
                          <>
                            <Paragraph style={{ marginBottom: 4 }}>
                              价格：<Text strong>¥{ticket.price_yuan.toFixed(2)}</Text>
                            </Paragraph>
                            <Paragraph style={{ marginBottom: 0 }}>
                              开售时间：
                              <Text style={{ marginLeft: 4 }}>
                                {ticket.sale_start ?? currentScreen?.sale_start ?? project.sale_time ?? "以实际页面为准"}
                              </Text>
                            </Paragraph>
                          </>
                        }
                      />
                    </List.Item>
                  )}
                />
              </div>

              <div>
                <Text strong>购票人</Text>
                <Select
                  mode="multiple"
                  loading={loadingBuyers}
                  style={{ width: "100%", marginTop: 8 }}
                  value={selectedBuyerIds}
                  placeholder="选择购票人（可多选）"
                  options={buyers.map((buyer) => ({
                    value: buyer.id,
                    label: `${buyer.name} (${buyer.tel})`,
                  }))}
                  onChange={(values) => setSelectedBuyerIds(values)}
                />
                <div style={{ marginTop: 12 }}>
                  <Text strong>联系手机号</Text>
                  <Input
                    style={{ width: "100%", marginTop: 8 }}
                    placeholder={
                      firstSelectedBuyer?.tel
                        ? `请输入真实手机号（${firstSelectedBuyer.tel}）`
                        : "请输入真实手机号"
                    }
                    value={contactTel}
                    onChange={(event) => setContactTel(event.target.value)}
                    maxLength={11}
                  />
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    B站购票人手机号已脱敏，需手动输入完整号码用于下单
                  </Text>
                </div>
                {buyers.length === 0 && !loadingBuyers ? (
                  <Alert
                    style={{ marginTop: 12 }}
                    type="warning"
                    showIcon
                    message="未获取到购票人"
                    description="请先在 B 站会员购中添加购票人信息，然后刷新当前页。"
                  />
                ) : null}
              </div>

              <Space style={{ justifyContent: "space-between", width: "100%" }}>
                <Text type="secondary">
                  当前选择将写入 `config.json`，供后续抢票阶段直接复用。
                </Text>
                <Button
                  type="primary"
                  disabled={selectedTicketId === null}
                  loading={saving}
                  onClick={handleSave}
                >
                  确认选择
                </Button>
              </Space>
            </Space>
          </Card>
        )}
      </Space>
    </>
  );
}

export default ShowDetail;
