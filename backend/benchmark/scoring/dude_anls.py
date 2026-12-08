# Vendored verbatim from github.com/Jordy-VL/DUDEeval @ 8bd6deac0f9747e344338e3850f02bf76744d888 (evaluate_submission.py).
# score_question() reproduces the per-question branch of evaluate_method() without changing it.
# Do not edit: benchmark scoring is frozen.

import logging

import numpy as np
from munkres import Munkres, make_cost_matrix


def levenshtein_distance(s1, s2):
    if len(s1) > len(s2):
        s1, s2 = s2, s1

    distances = range(len(s1) + 1)
    for i2, c2 in enumerate(s2):
        distances_ = [i2 + 1]
        for i1, c1 in enumerate(s1):
            if c1 == c2:
                distances_.append(distances[i1])
            else:
                distances_.append(1 + min((distances[i1], distances[i1 + 1], distances_[-1])))
        distances = distances_
    return distances[-1]


def parse_answers(pred_answers):
    if len(pred_answers) == 0:
        logging.warning("Mistaken unanswerable prediction")
        pred_answers = ""

    if isinstance(pred_answers, list):
        if len(pred_answers) > 1:
            logging.warning("Mistaken list prediction, assuming first")
        pred_answers = pred_answers[0]
    return pred_answers


def get_NLS(gt_answers, pred_answers, threshold):
    values = []

    pred_answers = parse_answers(pred_answers)

    for answer in gt_answers:
        # preprocess both the answers - gt and prediction
        gt_answer = " ".join(answer.strip().lower().split())
        det_answer = " ".join(pred_answers.strip().lower().split())

        dist = levenshtein_distance(gt_answer, det_answer)
        length = max(len(answer.upper()), len(pred_answers.upper()))
        values.append(0.0 if length == 0 else float(dist) / float(length))

    question_result = 1 - min(values)

    if question_result < threshold:
        question_result = 0

    return question_result


def get_best_matches_hungarian_munkers(anchor_list, matching_list):

    match_dict = {}
    match_matrix = []
    for anchor_item in anchor_list:
        NLS_dict = {}
        NLS_list = []
        for matching_item in matching_list:
            NLS = get_NLS([anchor_item], matching_item, threshold=0.5)
            NLS_dict[str(matching_item) + " "] = NLS
            NLS_list.append(NLS)

        match_dict[anchor_item] = NLS_dict
        match_matrix.append(NLS_list)

    return match_dict, match_matrix


def get_NLSL(gt_list, pred_list):
    if len(gt_list) < len(pred_list):
        anchor_list, matching_list = gt_list, pred_list

    else:
        anchor_list, matching_list = pred_list, gt_list

    match_dict, cost_matrix = get_best_matches_hungarian_munkers(anchor_list, matching_list)
    num_answers = max(len(set(gt_list)), len(pred_list))

    m = Munkres()
    m_cost_matrix = make_cost_matrix(cost_matrix)
    indexes = m.compute(m_cost_matrix)
    values = [cost_matrix[row][column] for row, column in indexes]
    NLSL = np.sum(values) / num_answers

    return NLSL


def score_question(gt_answer_type, gt_answers, pred_answers, anls_threshold=0.5):
    """Same branch as evaluate_method(): not-answerable maps [] -> [''], list types use NLSL, else NLS."""
    gt_answers, pred_answers = list(gt_answers), list(pred_answers)
    if gt_answer_type == "not-answerable":
        if gt_answers == []:
            gt_answers = [""]
        if pred_answers == []:
            pred_answers = [""]
    if "list" in gt_answer_type:
        return get_NLSL(gt_answers, pred_answers)
    return get_NLS(gt_answers, pred_answers, anls_threshold)
