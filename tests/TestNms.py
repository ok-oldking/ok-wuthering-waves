import unittest

from src.nms import nms_boxes


class NmsBoxesTest(unittest.TestCase):
    # Expected indices were recorded from cv2.dnn.NMSBoxes (OpenCV 5.0), which
    # ok-opencv-minimal leaves out; nms_boxes must keep returning the same.

    def check(self, boxes, scores, score_threshold, nms_threshold, expected):
        self.assertEqual(nms_boxes(boxes, scores, score_threshold, nms_threshold).tolist(), expected)

    def test_suppresses_overlaps_by_descending_score(self):
        boxes = [[10, 10, 50, 50], [12, 12, 50, 50], [100, 100, 30, 30], [105, 98, 30, 30],
                 [200, 0, 10, 10]]
        self.check(boxes, [0.9, 0.8, 0.7, 0.95, 0.55], 0.6, 0.45, [3, 0])

    def test_iou_equal_to_threshold_is_kept(self):
        self.check([[0, 0, 10, 10], [0, 0, 10, 5]], [0.9, 0.8], 0.1, 0.5, [0, 1])

    def test_ties_keep_input_order(self):
        self.check([[0, 0, 10, 10]] * 3, [0.7, 0.7, 0.7], 0.5, 0.45, [0])

    def test_empty_boxes_overlap_each_other(self):
        self.check([[0, 0, 0, 0], [0, 0, 0, 0], [5, 5, 4, 4]], [0.9, 0.8, 0.6], 0.5, 0.3, [0, 2])

    def test_score_must_exceed_threshold(self):
        self.check([[0, 0, 10, 10]], [0.5], 0.5, 0.45, [])

    def test_no_boxes(self):
        self.check([], [], 0.5, 0.45, [])


if __name__ == '__main__':
    unittest.main()
