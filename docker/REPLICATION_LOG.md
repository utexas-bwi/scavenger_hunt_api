---
venue: ICRA
year: 2021
repo: utexas-bwi__scavenger_hunt_api
url: https://github.com/utexas-bwi/scavenger_hunt_api
commit: 5bdee48
paper: A Scavenger Hunt for Service Robots
languages: C++
ros: ROS 1 Noetic
upstream_docker: none
replication_files: Dockerfile, docker/entrypoint.sh, docker/run_demo.sh, docker/demo.launch, docker/demo_client.py, docker/mock_server.py
base_image: ros:noetic-ros-base-focal
gpu_required: "no"
data: synthetic
demo: scavenger_hunt_node driven over ROS by a robot-side client against a local mock of the Scavenger Hunt website (get hunt, image and video proof upload, proof status, bad-password rejection)
run_command: docker build -t osrr/utexas-bwi__scavenger_hunt_api:demo . && docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void osrr/utexas-bwi__scavenger_hunt_api:demo
result: partial
result_detail: 12/12 API checks passed against a local mock website (2 tasks parsed, image proof JPEG mean abs err 0.60, video bytes identical, wrong password rejected); real website returns 403 and needs an account, paper's robot hunts not reproducible
fixes: none to source; build with catkin_tools (plain catkin_make fails on ${CMAKE_SOURCE_DIR}/include); mock server written for the unreleased website endpoints; launch overrides for domain/scratch_path/empty start-up login
image_size: 3.0 GB
build_minutes: 1
work_minutes: 35
date: "2026-12-17"
---

## Summary

The repository is the ROS 1 robot-side API of the Scavenger Hunt benchmark (ICRA 2021): a message package and a
C++ node (`scavenger_hunt_node`) that wraps libcurl calls to the Scavenger Hunt website (download a hunt's
tasks, upload image/video proofs, query proof status). It builds unchanged on ROS Noetic with catkin_tools.
The website itself is not released, needs an account (not registered, per rules) and answered HTTP 403 to
automated requests, so the demo runs the node against a local mock of the four PHP endpoints, written from the
request/response formats in `scavenger_hunt_client.cpp`. A robot-side client drives the node only through its ROS
interface; all 12 checks pass. Result `partial`: the API mechanism is verified, but the paper's contribution (the
benchmark website, hunts run by real robots, proof validation by users) cannot be reproduced.

## Repository

- `scavenger_hunt_api/scavenger_hunt_msgs`: `Login`, `Hunt`, `Task`, `Parameter`, `Proof` msgs; `GetHunt`,
  `SendProof`, `GetProofStatus` srvs.
- `scavenger_hunt_api/scavenger_hunt`: `ScavengerHuntClient` (libcurl + rapidxml), `scavenger_hunt_node`,
  `config/scavenger_hunt.yaml`, `launch/scavenger_hunt.launch`. `client_example.cpp` is not built (needs
  `bwi_scavenger_msgs` from another repo).
- No Dockerfile, no tests, no data. Triage: C++, no DL frameworks.

## Steps

1. Read README and sources. The README points to the website for an account; the API speaks multipart POST to
   `<domain>/script/{get_tasks,upload_proof,get_proof_status,get_proof_material_url}.php`, expects
   `<hunt name=..><task name= description= proof_format= proof_description= points= id=><parameter name= value=/>`
   XML, and parses `Proof ID: <n>` from the upload reply. The password is sent as a Java `String.hashCode()`.
2. `curl https://scavenger-hunt.cs.utexas.edu/` and `/public_html/api.php` -> HTTP 403. No account was created.
3. Wrote `Dockerfile` (`ros:noetic-ros-base-focal`, `python3-catkin-tools`, `ros-noetic-cv-bridge`,
   `libcurl4-openssl-dev`, `libopencv-dev`, `python3-opencv`), `catkin build -j3 -p1`, non-root user `scav`.
   First build succeeded (about 1 min). Only warning: `scavenger_hunt_structure.cpp:95: no return statement in
   function returning non-void` (`operator<<` for `Task`, unused by the node).
4. Checked that plain `catkin_make` fails (`fatal error: scavenger_hunt/scavenger_hunt_structure.h: No such file
   or directory`, because `include_directories(${CMAKE_SOURCE_DIR}/include)` points at the workspace `src/`), so
   the README's `catkin build` is required.
5. Wrote `docker/mock_server.py` (four endpoints, password-hash check, stores uploads + `uploads.json`),
   `docker/demo.launch` (loads the upstream yaml, overrides domain, scratch_path, and empties the start-up
   credentials so the client logs in through the `Login` topic), `docker/demo_client.py` and `docker/run_demo.sh`.
6. First run: 12/12 PASS. Removed a fixed `/tmp` default from the launch file, rebuilt, reran: 12/12 PASS.
   All containers run with `--cpus=3`, `-e NVIDIA_VISIBLE_DEVICES=void`; builds use `-j3 -p1`.

## Result

```
[demo] task id=101 'Find Object' (Find an object and take a picture of it, 10 pts) proof=image [object=mug]
[demo] task id=102 'Conduct Survey' (Ask a person a question, 25 pts) proof=video [question=What is your favourite colour?]
[demo] ok   get_hunt returns 2 tasks (got 2)
[demo] ok   task fields parsed
[demo] ok   unknown hunt returns no tasks
[demo] ok   image proof uploaded (proof id 5000)
[demo] ok   video proof uploaded (proof id 5001)
[demo] ok   proof 5000 status (status 1)
[demo] ok   proof 5001 status (status 1)
[demo] ok   upload with wrong password rejected (id 4294967295)
[demo] ok   website stored 2 proofs (got 2)
[demo] ok   proof task ids / durations
[demo] ok   uploaded JPEG matches the ROS image (proof.jpeg, 30060 bytes, mean abs err 0.60)
[demo] ok   uploaded video identical to file (65290 bytes)
[demo] 12/12 checks passed
[demo] RESULT: PASS
```

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/utexas-bwi__scavenger_hunt_api.git
cd utexas-bwi__scavenger_hunt_api
docker build -t osrr/utexas-bwi__scavenger_hunt_api:demo .
docker run --rm --cpus=3 osrr/utexas-bwi__scavenger_hunt_api:demo      # ends with [demo] RESULT: PASS
```

With a real account, put the credentials in `config/scavenger_hunt.yaml` (or a copy passed via
`config_path:=`) and run `roslaunch scavenger_hunt scavenger_hunt.launch` inside the container.

## Limitations / notes

- The website (task server, proof storage, user validation, leaderboard) is not in the repo and was not
  reachable (403); the mock follows the formats the C++ client expects, so the demo shows the client and node are
  self-consistent, not that they still match the live server.
- The paper's hunts run by real robots (BWI) and the proof-validation statistics cannot be reproduced.
- Observations in the code (not fixed, not hit by the demo): `operator<<(Task)` lacks `return stream;`;
  `get_proofs()` posts to `PROOFS_URL` without the domain prefix; `parse_hunt_xml` dereferences the root node
  before its null check; `delete` instead of `delete[]` for the XML buffers; `curl_download_file` leaks the handle
  and file on non-200 replies; the service callbacks dereference a null client if no login happened yet; the
  upstream yaml sets `scratch_path: ~` (YAML null), so the JPEG directory must be configured (not tested).

## Reviewer note (2026-12-17)

Partial is correct: the repository is only the ROS 1 robot-side client of the Scavenger Hunt website, the website is not released and needs an account (it returned 403 to automated requests), so every check ran against our own mock server written from the client code. This verifies the client's mechanism, not compatibility with the live service or anything from the paper's robot hunts.

Verified in the source at 5bdee48:
- `scavenger_hunt_client.cpp`: `get_proofs()` sets `CURLOPT_URL` to `PROOFS_URL` without `domain` (line 247, unlike lines 196 and 362); buffers from `new char[...]` (lines 78, 124) are freed with `delete` (lines 114, 145); `parse_hunt_xml` reads `root_node->first_attribute("name")` (line 83) before the null check (line 85); `curl_download_file` returns on a non-200 reply (lines 168-169) before `curl_easy_cleanup` and `fclose`; `strhash32` reimplements Java's `String.hashCode()` for the password, as the mock assumes.
- `scavenger_hunt_node.cpp`: `serve_hunt`, `send_proof` and `get_proof_status` call `scav_client->...` with `scav_client` still `nullptr` if no login has happened (no credentials at start-up and no `Login` message yet).
- `scavenger_hunt_structure.cpp`: `operator<<(Task)` has no `return stream;`.
- Plain `catkin_make` fails (`fatal error: scavenger_hunt/scavenger_hunt_structure.h: No such file or directory`) because `include_directories(${CMAKE_SOURCE_DIR}/include)` resolves to the workspace `src/`; `catkin build` (as the README says) works.
