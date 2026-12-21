-- Stable keys allow replay without overwriting local catalog changes.
INSERT INTO geo_core.industries (industry_id, industry_name)
VALUES ('education', '教育')
ON CONFLICT (industry_id) DO NOTHING;

INSERT INTO geo_core.ai_platforms (platform_id, platform_name)
VALUES ('deepseek', 'DeepSeek')
ON CONFLICT (platform_id) DO NOTHING;
