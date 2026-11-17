[out:json][timeout:120];
relation(35,-12,60,40)["admin_level"="2"](if:
  t["start_date"] <= "1914-07-28" &&
  (!is_tag("end_date") || t["end_date"] > "1914-07-28"));
way(r)["license"];
out tags;
