-- Виконується один раз, під час першої ініціалізації тому postgres_data.
-- Кожен сервіс отримує окрему схему (database-per-service у межах одного кластера),
-- PostGIS потрібен для геозапитів (пошук водіїв у радіусі, етап 3+).
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS users;
CREATE SCHEMA IF NOT EXISTS rides;
CREATE SCHEMA IF NOT EXISTS dispatch;
