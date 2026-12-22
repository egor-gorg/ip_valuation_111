#!/bin/bash
set -eu
base=http://127.0.0.1:18081/api/v1.1
token=$(curl -s "$base/auth/login" -H 'Content-Type: application/json' -d '{"username":"user1","password":"user1"}' | python -c 'import json,sys; print(json.load(sys.stdin)["token"])')
body='{"additional_revenue":1000000,"useful_life":5,"royalty_rate":0.15,"discount_rate":0.1,"risk_factor":0.3}'
echo 'POST /works/calc-individual (Bearer user1)'
curl -s "$base/works/calc-individual" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d "$body" -w '\nHTTP %{http_code}\n' | tee /tmp/ip_response.txt
echo; echo 'POST /works/calc-individual (risk_factor=0)'
curl -s "$base/works/calc-individual" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d "${body/0.3/0}" -w '\nHTTP %{http_code}\n'
echo; echo 'GET /admin/run-tests-individual (Bearer user1)'
curl -s "$base/admin/run-tests-individual" -H "Authorization: Bearer $token" -w '\nHTTP %{http_code}\n'
