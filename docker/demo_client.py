#!/usr/bin/env python3
"""Robot-side demo of the Scavenger Hunt API (ROS 1).

Talks only to scavenger_hunt_node through its ROS interface (login topic,
get_hunt / send_proof / get_proof_status services), like a robot would, and
then checks what the (mock) website received. Prints "[demo] RESULT: PASS|FAIL".
"""
import json
import os
import sys
import time

import cv2
import numpy as np
import rospy
from sensor_msgs.msg import Image
from scavenger_hunt_msgs.msg import Login, Proof
from scavenger_hunt_msgs.srv import GetHunt, GetProofStatus, SendProof

UPLOAD_FAILED = 0xFFFFFFFF  # (unsigned long)-1 truncated to the uint32 response field
PROOF_CORRECT = 1
checks = []


def check(name, ok, detail=""):
    checks.append(ok)
    print("[demo] %-4s %s %s" % ("ok" if ok else "FAIL", name, detail), flush=True)


def login(pub, email, password):
    pub.publish(Login(username=email, password=password))
    time.sleep(1.0)  # the node replaces its client in the topic callback


def synthetic_image(height=480, width=640):
    yy, xx = np.mgrid[0:height, 0:width]
    img = np.zeros((height, width, 3), np.uint8)
    img[..., 0] = (xx * 255 // width).astype(np.uint8)
    img[..., 1] = (yy * 255 // height).astype(np.uint8)
    cv2.circle(img, (width // 2, height // 2), 80, (0, 0, 255), -1)  # the "mug"
    return img


def to_msg(img):
    msg = Image(height=img.shape[0], width=img.shape[1], encoding="bgr8", is_bigendian=0,
                step=img.shape[1] * 3)
    msg.data = img.tobytes()
    return msg


def write_video(path, frames=20):
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for i in range(frames):
        frame = np.full((240, 320, 3), 40, np.uint8)
        cv2.putText(frame, "answer %d" % i, (40, 130), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        writer.write(frame)
    writer.release()


def main():
    store = os.environ["SCAV_STORE"]
    work = os.environ["SCAV_WORK"]
    rospy.init_node("scavenger_demo_client")
    for srv in ("/scavenger_hunt/get_hunt", "/scavenger_hunt/send_proof", "/scavenger_hunt/get_proof_status"):
        rospy.wait_for_service(srv, timeout=30)
    get_hunt = rospy.ServiceProxy("/scavenger_hunt/get_hunt", GetHunt)
    send_proof = rospy.ServiceProxy("/scavenger_hunt/send_proof", SendProof)
    proof_status = rospy.ServiceProxy("/scavenger_hunt/get_proof_status", GetProofStatus)
    pub = rospy.Publisher("/scavenger_hunt/login", Login, queue_size=1, latch=True)
    login(pub, "robot@example.org", "demo-password")

    # 1. Download the hunt
    hunt = get_hunt(hunt_name="Demo Hunt").hunt
    for t in hunt.tasks:
        params = ", ".join("%s=%s" % (p.name, p.value) for p in t.parameters)
        print("[demo] task id=%d '%s' (%s, %d pts) proof=%s [%s]"
              % (t.id, t.name, t.description, t.point_value, t.proof_format, params), flush=True)
    check("get_hunt returns 2 tasks", len(hunt.tasks) == 2, "(got %d)" % len(hunt.tasks))
    check("task fields parsed",
          len(hunt.tasks) == 2 and hunt.tasks[0].id == 101 and hunt.tasks[1].point_value == 25
          and hunt.tasks[0].parameters[0].value == "mug" and hunt.tasks[0].hunt_name == "Demo Hunt")
    unknown = get_hunt(hunt_name="No Such Hunt").hunt
    check("unknown hunt returns no tasks", len(unknown.tasks) == 0)
    if len(hunt.tasks) != 2:
        return False
    find_task, survey_task = hunt.tasks

    # 2. Image proof (sensor_msgs/Image -> JPEG -> upload)
    img = synthetic_image()
    proof = Proof(image=to_msg(img), type=Proof.TYPE_IMAGE, task_duration=42.5)
    img_id = send_proof(task=find_task, proof=proof).id
    check("image proof uploaded", img_id != UPLOAD_FAILED, "(proof id %d)" % img_id)

    # 3. Video proof (file path)
    video = os.path.join(work, "survey.avi")
    write_video(video)
    proof = Proof(file_path=video, type=Proof.TYPE_VIDEO, task_duration=88.0)
    vid_id = send_proof(task=survey_task, proof=proof).id
    check("video proof uploaded", vid_id != UPLOAD_FAILED, "(proof id %d)" % vid_id)

    # 4. Proof status
    for pid in (img_id, vid_id):
        status = proof_status(id=pid).status
        check("proof %d status" % pid, status == PROOF_CORRECT, "(status %d)" % status)

    # 5. Wrong password: the website must reject the password hash
    login(pub, "robot@example.org", "wrong-password")
    bad_id = send_proof(task=find_task, proof=Proof(image=to_msg(img), type=Proof.TYPE_IMAGE)).id
    check("upload with wrong password rejected", bad_id == UPLOAD_FAILED, "(id %d)" % bad_id)

    # 6. What did the website receive?
    with open(os.path.join(store, "uploads.json")) as f:
        uploads = json.load(f)
    check("website stored 2 proofs", len(uploads) == 2, "(got %d)" % len(uploads))
    if len(uploads) == 2:
        up_img, up_vid = uploads
        check("proof task ids / durations",
              (up_img["instr_id"], up_vid["instr_id"]) == (101, 102)
              and abs(up_img["time"] - 42.5) < 1e-6 and abs(up_vid["time"] - 88.0) < 1e-6)
        got = cv2.imread(os.path.join(store, up_img["stored_as"]))
        ok = got is not None and got.shape == img.shape
        err = float(np.abs(got.astype(np.int16) - img).mean()) if ok else -1.0
        check("uploaded JPEG matches the ROS image", ok and err < 3.0,
              "(%s, %d bytes, mean abs err %.2f)" % (up_img["filename"], up_img["bytes"], err))
        with open(video, "rb") as f:
            original = f.read()
        with open(os.path.join(store, up_vid["stored_as"]), "rb") as f:
            check("uploaded video identical to file", f.read() == original, "(%d bytes)" % len(original))
    return all(checks)


if __name__ == "__main__":
    passed = main()
    print("[demo] %d/%d checks passed" % (sum(checks), len(checks)))
    print("[demo] RESULT: %s" % ("PASS" if passed else "FAIL"), flush=True)
    sys.exit(0 if passed else 1)
