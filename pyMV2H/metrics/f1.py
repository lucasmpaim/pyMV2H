def f1_score(true_positives, false_positives, false_negatives, return_details=False):
    """
    The F1 score, and with return_details also the precision and the recall. All are 0 without true positives.
    """
    if true_positives == 0:
        precision = recall = f1 = 0.
    else:
        precision = true_positives / (true_positives + false_positives)
        recall = true_positives / (true_positives + false_negatives)
        f1 = 2. * recall * precision / (recall + precision)

    if return_details:
        return f1, precision, recall
    return f1
