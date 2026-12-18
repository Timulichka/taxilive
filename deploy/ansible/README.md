# Ansible: платформа етапу 5

Плейбук `platform.yml` розгортає в кластері все, що потрібно для експлуатації TaxiLive:
kube-prometheus-stack (Prometheus, Alertmanager, Grafana), Loki і Grafana Alloy (журнали),
Jaeger (трейси), Argo Rollouts (canary), дашборд Grafana і правила SLO/сповіщень
з каталогу `deploy/monitoring`. Модулі колекції `kubernetes.core` працюють на керуючому вузлі
(`ansible_connection=local`) і звертаються до API кластера за змінною `KUBECONFIG`.

```bash
cd deploy/ansible
ansible-playbook -i inventory.ini platform.yml --syntax-check
ansible-playbook -i inventory.ini platform.yml --check     # що зміниться
ansible-playbook -i inventory.ini platform.yml             # застосування
ansible-playbook -i inventory.ini platform.yml             # повторно: changed=0
```

Версії чартів зафіксовано в `group_vars/k8s.yml`; оновлення платформи - зміна версії в pull request
і повторний запуск плейбука. Пароль адміністратора Grafana генерується один раз і зберігається лише
в Secret `monitoring/grafana-admin`.

Вимоги до керуючого вузла: Ansible (ansible-core 2.16+, колекція kubernetes.core), Python-клієнт
`kubernetes`, Helm 3. У ЛР6 це контейнер `lab6-control` з репозиторію lab6-ansible.
