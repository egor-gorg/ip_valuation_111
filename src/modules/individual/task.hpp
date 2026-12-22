#pragma once
// Adapter for mal-corp/rest-c (MIT); see upstream task.hpp.
#include <algorithm>
#include <string>
#include "../../lib/httplib.h"
#include "../../database.hpp"
#include "../../json.hpp"
#include "../../routes/auth.hpp"
#include "variant_mine.hpp"

namespace Individual {
inline void init_routes(httplib::Server& svr) {
    svr.Post("/api/v1.1/works/calc-individual",
      [](const httplib::Request& req, httplib::Response& res) {
        std::string role, name;
        int uid = Auth::auth(req, role, name);
        if (!uid) { res.status = 401; return; }
        auto in = TaskVariant::parse(req.body);
        auto err = TaskVariant::validate(in);
        if (!err.empty()) {
            JObj o; o.str("error", err);
            res.status = 400;
            res.set_content(o.str(), "application/json");
            return;
        }
        auto result = TaskVariant::to_json(TaskVariant::calculate(in));
        db_run("INSERT INTO works (user_id,datetime,input_json,result_json) "
               "VALUES (?,?,?,?);",
               {std::to_string(uid), now_iso(), req.body, result});
        res.set_content(result, "application/json");
    });
    svr.Get("/api/v1.1/works/history-individual",
      [](const httplib::Request& req, httplib::Response& res) {
        std::string role, name;
        int uid = Auth::auth(req, role, name);
        if (!uid) { res.status = 401; return; }
        int limit = MAX_HISTORY_LIMIT;
        if (req.has_param("limit")) {
            try {
                limit = std::clamp(std::stoi(req.get_param_value("limit")),
                                  1, limit);
            } catch (...) {}
        }
        JArr arr;
        // Filter results of the individual variant, not the demo module.
        for (auto& r : db_all(
            "SELECT id,datetime,input_json,result_json FROM works "
            "WHERE user_id=" + std::to_string(uid) +
            " AND result_json LIKE '%\"ip_value\"%' ORDER BY id DESC LIMIT " +
            std::to_string(limit) + ";")) {
            JObj o;
            o.int_("id", std::stoll(r[0]));
            o.str("datetime", r[1]);
            o.raw("input", r[2]);
            o.raw("result", r[3]);
            arr.add(o.str());
        }
        res.set_content(arr.str(), "application/json");
    });
}
} // namespace Individual
