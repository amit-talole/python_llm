def findMedianSortedArrays( nums1: list[int], nums2: list[int]) -> float:

    # merge both array and sorting 
    merge  = sorted(nums1 + nums2)

    # find the length of the merged array
    length = len(merge) 

    print("Merged array:", merge)
    print("Length of merged array:", length)
    print("Middle index:", length // 2 - 1)

    if length % 2 == 0:
        return (merge[length // 2 - 1] + merge[length // 2]) / 2
    else:
        return merge[length // 2]

print(findMedianSortedArrays([1, 3], [2]))  # Output: 2.5        