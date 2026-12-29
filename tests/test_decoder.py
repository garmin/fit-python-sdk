'''test_decoder.py: Contains the set of tests for the decoder class in the Python FIT SDK'''

###########################################################################################
# Copyright 2026 Garmin International, Inc.
# Licensed under the Flexible and Interoperable Data Transfer (FIT) Protocol License; you
# may not use this file except in compliance with the Flexible and Interoperable Data
# Transfer (FIT) Protocol License.
###########################################################################################


from datetime import datetime, timezone
import struct

import pytest
from garmin_fit_sdk import Decoder, Profile, Stream, CrcCalculator
from garmin_fit_sdk import fit as FIT
from garmin_fit_sdk.decoder import DecodeMode

from tests.data import Data
from tests.test_encoder import _encode_then_decode, DEFAULT_CUSTOM_MESG_NUM, _add_custom_mesg_to_profile


class TestCheckIntegrity:
    '''Set of tests verify that the decoder class correctly tests the integrity of one or more fit files.'''
    @pytest.mark.parametrize(
        "data,expected_value",
        [
            (bytearray(), False),
            (Data.fit_file_invalid, False),
            (Data.fit_file_minimum, True),
            (Data.fit_file_short, True),

            (Data.fit_file_incorrect_data_size, False)
        ], ids=["Empty File", "Invalid Fit File", "Minimum Size Fit File",
                "Fit File with Messages", "Incorrect Data Size"]
    )
    def test_check_integrity(self, data, expected_value):
        '''Tests the validity of the decoder when it checks a fit file's integrity.'''
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        assert decoder.check_integrity() == expected_value

    def test_check_integrity_is_fit_fail(self, mocker):
        '''Tests that an invalid fit file will fail when checking integrity.'''
        stream = Stream.from_byte_array(Data.fit_file_short)
        mocker.patch('garmin_fit_sdk.Decoder.is_fit', return_value=False)
        decoder = Decoder(stream)

        assert decoder.check_integrity() is False

    @pytest.mark.parametrize(
        "data,expected_value",
        [
            (Data.fit_file_invalid, False),
            (Data.fit_file_minimum, True),
            (Data.fit_file_short, True),
            (bytearray(), False),
            (bytearray([0xE]), False),
            (bytearray([0x0A, 0x10, 0xD9, 0x07, 0x00, 0x00, 0x00, 0x00,
                        0x2E, 0x46, 0x49, 0x54, 0x91, 0x33, 0x00, 0x00]), False),
            (bytearray([0x0E, 0x10, 0xD9, 0x07, 0x00, 0x00, 0x00, 0x00,
                        0x2C, 0x46, 0x49, 0x54, 0x91, 0x33, 0x00, 0x00]), False),
        ], ids=["Invalid Fit File", "Minimum Size Fit File", "Fit File with Messages",
                "Empty File", "Input Length < 14", "Header Size != 14 || 12", "Data Type != .FIT"]
    )
    def test_is_fit(self, data, expected_value):
        '''Tests the validity of the decoder function used to determine if a file is a valid fit file.'''
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        assert decoder.is_fit() == expected_value

class TestDecoderConstructor:
    '''Set of tests that test the functionality of the Decoder constructor'''
    def test_fails_if_stream_is_none(self):
        '''Tests that the decoder will properly throw an error if a stream that is None is provided.'''
    try:
        decoder = Decoder(None)
        assert False
    except RuntimeError:
        assert True

class TestSkipHeaderDecodeMode:
    '''Set of tests that test the fuctionality of the skip header decode mode'''
    def test_invalid_header_with_skip_header(self):
        '''Tests that file with invalid header should not fail when decode mode is skip header'''
        stream = Stream.from_byte_array(Data.fit_file_short_invalid_header)
        decoder = Decoder(stream)
        messages, errors = decoder.read(decode_mode = DecodeMode.SKIP_HEADER)

        assert len(errors) == 0
        assert len(messages['file_id_mesgs']) == 1

    def test_invalid_header_without_skip_header(self):
        '''Tests that file with invalid header should fail when decode mode is normal'''
        stream = Stream.from_byte_array(Data.fit_file_short_invalid_header)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 1

    def test_valid_header_with_skip_header(self):
        '''Tests that file with valid header should not fail when decode mode is skip header'''
        stream = Stream.from_byte_array(Data.fit_file_short)
        decoder = Decoder(stream)
        messages, errors = decoder.read(decode_mode = DecodeMode.SKIP_HEADER)

        assert len(errors) == 0
        assert len(messages['file_id_mesgs']) == 1

    def test_invalid_crc_with_skip_header(self):
        '''Tests that file with invalid CRC should not fail when decode mode is skip header'''
        stream = Stream.from_byte_array(Data.fit_file_short_new_invalid_crc)
        decoder = Decoder(stream)
        messages, errors = decoder.read(decode_mode = DecodeMode.SKIP_HEADER)

        assert len(errors) == 0
        assert len(messages['file_id_mesgs']) == 1

class TestDataOnlyDecodeMode:
    '''Set of tests that test the fuctionality of the data only decode mode'''
    def test_no_header_with_data_only(self):
        '''Tests that file with no header should not fail when decode mode is data only'''
        stream = Stream.from_byte_array(Data.fit_file_short_data_only)
        decoder = Decoder(stream)
        messages, errors = decoder.read(decode_mode = DecodeMode.DATA_ONLY)

        assert len(errors) == 0
        assert len(messages['file_id_mesgs']) == 1

    def test_no_header_without_data_only(self):
        '''Tests that file with no header fails when decode mode is data only'''
        stream = Stream.from_byte_array(Data.fit_file_short_data_only)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 1

    def test_invalid_crc_with_data_only(self):
        '''Tests that file with invalid CRC should not fail when decode mode is data only'''
        stream = Stream.from_byte_array(Data.fit_file_short_new_invalid_crc[14:])
        decoder = Decoder(stream)
        messages, errors = decoder.read(decode_mode = DecodeMode.DATA_ONLY)

        assert len(errors) == 0
        assert len(messages['file_id_mesgs']) == 1

class TestReadFileHeader:
    '''Set of tests that test the functionality of reading file headers and the File Header class'''
    def test_read_file_header(self):
        '''Tests reading the file header with the decoder and decoding the profile and protocol versions.'''
        stream = Stream.from_byte_array(Data.fit_file_minimum)
        decoder = Decoder(stream)

        file_header = decoder.read_file_header(stream)

        assert file_header.header_size == 14
        assert file_header.protocol_version == 32
        assert file_header.profile_version == 2187
        assert file_header.data_size == 0
        assert file_header.data_type == [b'.FIT']
        assert file_header.header_crc == 18573
        assert file_header.file_total_size == 14

    def test_read_file_header_dict(self):
        '''Tests reading the file header and converting the class to a dictionary.'''
        stream = Stream.from_byte_array(Data.fit_file_minimum)
        decoder = Decoder(stream)

        file_header = decoder.read_file_header(stream)
        file_header_dict = file_header.get_dict()

        protocol_version = (file_header.protocol_version >> 4) + ((file_header.protocol_version & 0x0F) / 10)
        profile_version = file_header.profile_version / 1000 if file_header.profile_version > 2199 else 100

        assert file_header.header_size == file_header_dict['header_size']
        assert protocol_version == file_header_dict['protocol_version']
        assert profile_version == file_header_dict['profile_version']
        assert file_header.data_size == file_header_dict['data_size']
        assert file_header.data_type == file_header_dict['data_type']
        assert file_header.header_crc == file_header_dict['header_crc']
        assert file_header.file_total_size == file_header_dict['file_total_size']

class TestDecoderRead():
    '''Set of tests that verify the validity and accuracy of the decoder when reading files.'''
    @pytest.mark.parametrize(
        "data,num_messages",
        [
            (Data.fit_file_minimum, 0),
            (Data.fit_file_short, 2),
            (Data.fit_file_short_new, 1),
            (Data.fit_file_chained, 4)
        ], ids=["Fit File Minimum", "Fit File Short with Invalids", "Fit File Short", "Chained Fit File"]
    )
    def test_successful_read(self, data, num_messages):
        '''Tests that the decoder successfully reads fit files and returns the correct number of messages.'''
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0
        assert decoder.get_num_messages() == num_messages

    def test_stream_not_reset(self):
        '''Tests that the decoder does not reset the stream before decoding.'''
        stream = Stream.from_byte_array(Data.fit_file_short)
        decoder = Decoder(stream)
        decoder.read()

        assert stream.position() == stream.get_length()
        messages, errors = decoder.read()
        assert len(errors) == 0 and len(messages) == 0

    def test_compressed_timestamp_message_should_throw(self):
        '''Tests that the decoder should throw an error when reading a message with a compressed timestamp'''
        stream = Stream.from_byte_array(Data.fit_file_short_compressed_timestamp)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 1
        assert "Unexpected compressed timestamp header found" in str(errors[0])

    def test_read_incorrect_field_def_size(self):
        '''Tests that the decoder doesn't break when reading a message with an incorrect field definition size.'''
        stream = Stream.from_byte_array(Data.fit_file_short_with_wrong_field_def_size)
        decoder = Decoder(stream)
        messages, errors = decoder.read(convert_datetimes_to_dates=False)

        assert len(errors) == 0
        assert "time_created" in messages["file_id_mesgs"][0]

    def test_invalid_crc_should_fail(self):
        '''Test decoder should fail when CRC is invalid'''
        stream = Stream.from_byte_array(Data.fit_file_short_invalid_CRC)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 1
        assert len(messages['file_id_mesgs']) == 1


    @pytest.mark.parametrize(
        "data,expected_output",
        [
            (Data.fit_file_short_new, {'file_id_mesgs' : [{'manufacturer': 'garmin', 'type': 'activity', 'time_created': 1000000000, 'product_name': 'abcdefghi'}]}),
            (Data.fit_file_short_none_array, {'file_id_mesgs' : [{'manufacturer': 'garmin', 'type': 'activity', 'time_created': 1000000000}]})
        ], ids=["Fit File Short", "Fit File Short w/ Invalid String"]
    )
    def test_read_decoder_output(self, data, expected_output):
        '''Tests the validity of the decoder's output after reading a fit file.'''
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        messages, errors = decoder.read(convert_datetimes_to_dates=False)
        assert expected_output == messages
        assert len(errors) == 0


    @pytest.mark.parametrize(
        "option_status,expected_value",
        [
            (True, -127),
            (False, 1865),
            (None, -127)
        ], ids=["Set to True", "Set to False", "Default Should Apply Scale and Offset"]
    )
    def test_apply_scale_and_offset(self, option_status, expected_value):
        '''Tests the validity of applying scales and offsets to the decoded fields.'''
        stream = Stream.from_file('tests/fits/ActivityDevFields.fit')
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(apply_scale_and_offset=option_status, merge_heart_rates=False)
        else:
            messages, errors = decoder.read()
        assert len(errors) == 0
        assert messages['record_mesgs'][0]['altitude'] == expected_value

    def test_scale_and_offset_apply_to_arrays(self):
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        left_power_phase = messages['record_mesgs'][28]['left_power_phase']
        left_power_phase_peak = messages['record_mesgs'][28]['left_power_phase_peak']

        right_power_phase = messages['record_mesgs'][28]['right_power_phase']
        right_power_phase_peak = messages['record_mesgs'][28]['right_power_phase_peak']

        assert left_power_phase == [337.5000052734376, 199.68750312011724]
        assert left_power_phase_peak == [75.93750118652346, 104.0625016259766]
        assert right_power_phase == [7.031250109863283, 205.31250320800785]
        assert right_power_phase_peak == [70.31250109863284, 106.8750016699219]

    def test_scale_and_offset_correct_type_conversion(self):
        '''Tests applying scale and offset producing the correct data type.'''
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        assert messages['record_mesgs'][0]['power'] == 0
        assert isinstance(messages['record_mesgs'][0]['power'], int) is True

        assert messages['file_id_mesgs'][0]['product'] == 3843
        assert isinstance(messages['file_id_mesgs'][0]['product'], int) is True

        assert isinstance(messages['event_mesgs'][4]['rear_gear_num'], int) is True

    @pytest.mark.parametrize(
        "option_status,expected_value",
        [
            (True, datetime.fromtimestamp(1000000000 + 631065600, timezone.utc)),
            (False, 1000000000),
            (None, datetime.fromtimestamp(1000000000 + 631065600, timezone.utc))
        ], ids=["Set to True", "Set to False", "Default Should Convert Timestamps"]
    )
    def test_convert_datetimes_to_python_datetimes(self, option_status, expected_value):
        '''Tests the validity of converting timestamps to python datetimes when decoding files.'''
        stream = Stream.from_byte_array(Data.fit_file_short_new)
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(convert_datetimes_to_dates=option_status)
        else:
            messages, errors = decoder.read()

        assert len(errors) == 0

        if option_status is False:
            assert messages['file_id_mesgs'][0]['time_created'] == expected_value
        else:
            assert str(messages['file_id_mesgs'][0]['time_created']) == str(expected_value.replace(tzinfo=timezone.utc))

    @pytest.mark.parametrize(
        "option_status,expected_type_value",
        [
            (True, 'activity'),
            (False, 4),
            (None, 'activity')
        ], ids=["Set to True", "Set to False", "Default Should Convert"]
    )
    def test_convert_types_to_strings(self, option_status, expected_type_value):
        '''Tests the validity of converting types to strings when decoding files.'''
        stream = Stream.from_byte_array(Data.fit_file_short_new)
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(convert_types_to_strings=option_status)
        else:
            messages, errors = decoder.read()
        assert len(errors) == 0
        assert messages['file_id_mesgs'][0]['type'] == expected_type_value

    @pytest.mark.parametrize(
        "option_status,expected_value",
        [
            (True, 'right'),
            (False, 0x80),
            (None, 'right')
        ], ids=["Set to True", "Set to False", "Default Should Convert"]
    )
    def test_convert_non_enum_types_to_strings(self, option_status, expected_value):
        '''Tests the validity of converting device_index enum to string when decoding files.'''
        stream = Stream.from_byte_array(Data.fit_file_short_nonenum_type)
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(convert_types_to_strings=option_status)
        else:
            messages, errors = decoder.read()
        assert len(errors) == 0
        assert messages['record_mesgs'][0]['left_right_balance'] == expected_value

    @pytest.mark.parametrize(
        "field_key,expected_value",
        [
            (0, pytest.approx(3.0, 0.1)),
            (2, [-10, 12]),
            (3, ['Hello!', 'Good Job!'])
        ], ids=["Single Value", "Array of Values", "String Value(s)"]
    )
    def test_read_developer_data(self, field_key, expected_value):
        '''Tests the validity of reading developer data from a fit file'''
        stream = Stream.from_file('tests/fits/ActivityDevFields.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 0
        assert len(messages['record_mesgs']) == 3601 and len(messages['session_mesgs']) == 1

        assert messages['session_mesgs'][0]['developer_fields'][field_key] == expected_value

    def test_read_dev_data_no_field_description(self):
        '''Tests reading past dev data with no field description message or dev data ID.'''

        stream = Stream.from_byte_array(Data.fit_file_dev_data_missing_field_description)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 0 and len(messages['activity_mesgs']) == 1

    def test_read_field_description_no_matching_dev_data_mesg(self):
        '''Tests reading a field description message with no matching dev data message does not return an error.'''
        stream = Stream.from_byte_array(Data.fit_file_field_decription_missing_dev_data_mesg)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 0 and len(messages['field_description_mesgs']) == 1

    def test_read_multibyte_dev_data(self):
        '''Tests reading developer data with a multi-byte base type.'''
        stream = Stream.from_byte_array(Data.fit_file_short_multibyte_dev_data)
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 0 and len(messages['session_mesgs']) == 1
        assert messages['session_mesgs'][0]['developer_fields'][0] == 1234

    @staticmethod
    def _build_dev_data_fit_file(fit_base_type_id, dev_field_size, dev_field_bytes):
        '''Builds a fit file with a developer field description followed by two session messages that use it.'''
        def mesg_definition(local_num, global_mesg_num, fields, dev_fields=()):
            data = bytearray([0x40 | local_num | (0x20 if dev_fields else 0), 0x00, 0x00])
            data += struct.pack('<HB', global_mesg_num, len(fields))
            for field in fields:
                data += bytearray(field)
            if dev_fields:
                data.append(len(dev_fields))
                for dev_field in dev_fields:
                    data += bytearray(dev_field)
            return data

        mesg_nums = Profile['mesg_num']
        data = bytearray()
        data += mesg_definition(0, mesg_nums['DEVELOPER_DATA_ID'], [(3, 1, FIT.BASE_TYPE['UINT8'])])
        data += bytearray([0x00, 0x00])
        data += mesg_definition(1, mesg_nums['FIELD_DESCRIPTION'], [
            (0, 1, FIT.BASE_TYPE['UINT8']), (1, 1, FIT.BASE_TYPE['UINT8']), (2, 1, FIT.BASE_TYPE['UINT8'])])
        data += bytearray([0x01, 0x00, 0x01, fit_base_type_id])
        data += mesg_definition(2, mesg_nums['SESSION'], [(253, 4, FIT.BASE_TYPE['UINT32Z'])], [(1, dev_field_size, 0)])
        for timestamp in (1000, 2000):
            data += bytearray([0x02]) + struct.pack('<I', timestamp) + bytearray(dev_field_bytes)

        header = bytearray(struct.pack('<BBHI4s', 14, 0x20, 2132, len(data), b'.FIT'))
        header += struct.pack('<H', CrcCalculator.calculate_crc(header, 0, 12))
        file_data = header + data
        return bytearray(file_data + struct.pack('<H', CrcCalculator.calculate_crc(file_data, 0, len(file_data))))

    @pytest.mark.parametrize(
        "fit_base_type_id,dev_field_size,dev_field_bytes",
        [
            pytest.param(FIT.BASE_TYPE['UINT16'], 3, [0x01, 0x02, 0x03], id="size not multiple of base type"),
            pytest.param(FIT.BASE_TYPE['UINT32'], 6, [0x01, 0x02, 0x03, 0x04, 0x05, 0x06], id="size not multiple of 4 byte base type"),
            pytest.param(FIT.BASE_TYPE['UINT16'], 0, [], id="zero size"),
        ])
    def test_read_dev_data_size_not_multiple_of_base_type(self, fit_base_type_id, dev_field_size, dev_field_bytes):
        '''Tests that a developer field that cannot hold a whole number of elements is skipped without an error.'''
        stream = Stream.from_byte_array(self._build_dev_data_fit_file(fit_base_type_id, dev_field_size, dev_field_bytes))
        messages, errors = Decoder(stream).read()

        assert len(errors) == 0
        assert len(messages['session_mesgs']) == 2
        assert all('developer_fields' not in mesg for mesg in messages['session_mesgs'])

    def test_read_dev_data_unsupported_base_type(self):
        '''Tests that a developer field whose field description has an unsupported base type is skipped without an error.'''
        stream = Stream.from_byte_array(self._build_dev_data_fit_file(0x1F, 2, [0x01, 0x02]))
        messages, errors = Decoder(stream).read()

        assert len(errors) == 0
        assert len(messages['session_mesgs']) == 2
        assert all('developer_fields' not in mesg for mesg in messages['session_mesgs'])

    @pytest.mark.parametrize(
        "option_status",
        [
            (True),
            (False),
            (None)
        ], ids=["Set to True", "Set to False", "Default should have CRC calculations enabled"]
    )
    def test_enable_crc_options(self, mocker, option_status):
        '''Tests enabling and disabling CRC calculation when decoding a FIT file.'''
        spy_add_bytes = mocker.spy(CrcCalculator, "add_bytes")
        spy_get_crc = mocker.spy(CrcCalculator, "get_crc")

        stream = Stream.from_byte_array(Data.fit_file_short)
        decoder = Decoder(stream)

        if option_status is not None:
            messages, errors = decoder.read(enable_crc_check=option_status)
        else:
            messages, errors = decoder.read()

        assert len(errors) == 0

        assert spy_add_bytes.call_count == 0 if option_status is False else spy_add_bytes.call_count > 0
        assert spy_get_crc.call_count == 0 if option_status is False else spy_get_crc.call_count > 0

    @pytest.mark.parametrize(
        "option_status, data, expected_error_status",
        [
            (True, Data.fit_file_short_new, False),
            (True, Data.fit_file_short_new_invalid_crc, True),
            (False, Data.fit_file_short_new, False),
            (False, Data.fit_file_short_new_invalid_crc, False),
        ], ids=["With CRC | Valid File", "With CRC | Invalid File", "Without CRC | Valid File", "Without CRC | Invalid File"]
    )
    def test_enable_crc_options_errors_returned(self, option_status, data, expected_error_status):
        '''Tests if errors are returned when decoding a file when CRC calculations are enabled or disabled.'''
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        messages, errors = decoder.read(enable_crc_check=option_status)

        assert len(errors) == 0 if expected_error_status is False else len(errors) > 0

    @pytest.mark.parametrize(
        "option_status",
        [
            (True),
            (False),
            (None)
        ], ids=["Set to True", "Set to False", "Default should expand sub fields"]
    )
    def test_expand_sub_fields_options(self, option_status):
        '''Tests the validity of expanding sub fields of messages decoded from a fit file'''
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(expand_sub_fields=option_status, convert_types_to_strings=False)
        else:
            messages, errors = decoder.read(convert_types_to_strings=False)

        assert len(errors) == 0
        assert decoder.get_num_messages() == 2055

        for message in (message for message in messages['event_mesgs'] if message['event'] == 'rider_position_change'):
            if option_status is True or option_status is None:
                assert message['rider_position'] == message['data']

    @pytest.mark.parametrize(
        "option_status, is_integer",
        [
            (True, False),
            (False, True),
        ], ids=["Convert Types is True, No Ints", "Convert Types is True, All Ints"]
    )
    def test_expand_sub_fields_convert_types_to_strings(self, option_status, is_integer):
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read(convert_types_to_strings=option_status)

        assert len(errors) == 0

        rider_position_event_mesgs = [mesg for mesg in messages['event_mesgs'] if 'rider_position' in mesg]

        for mesg in rider_position_event_mesgs:
            assert isinstance(mesg['rider_position'], int) is is_integer

    @pytest.mark.parametrize(
        "option_status, data, distances",
        [
            (True, Data.fit_file_800m_repeats_little_endian, [4000, 800, 200, 1000]),
            (False, Data.fit_file_800m_repeats_little_endian, [400000, 80000, 20000, 100000]),
            (True, Data.fit_file_800m_repeats_big_endian, [4000, 800, 200, 1000]),
            (False, Data.fit_file_800m_repeats_big_endian, [400000, 80000, 20000, 100000]),
        ], ids=["Apply Scale and Offset is True, Little Endian", "Apply Scale and Offset is False, Little Endian",
        "Apply Scale and Offset is True, Big Endian", "Apply Scale and Offset is False, Big Endian"]
    )
    def test_expand_sub_fields_scale_and_offset(self, option_status, data, distances):
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        messages, errors = decoder.read(apply_scale_and_offset=option_status, merge_heart_rates=False)

        assert len(errors) == 0

        duration_distance_workout_step_mesgs = [mesg for mesg in messages['workout_step_mesgs'] if 'duration_distance' in mesg]

        for mesg, distance in zip(duration_distance_workout_step_mesgs, distances):
            assert mesg['duration_distance'] == distance

    def test_messages_with_no_fields(self):
        '''Tests reading messages with no fields assigned in their message definition'''
        stream = Stream.from_byte_array(Data.fit_file_messages_with_no_fields)
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        serial_number = 3452116910

        assert len(messages['pad_mesgs']) == 1
        assert len(messages['file_id_mesgs']) == 2

        assert messages['pad_mesgs'][0] == {}

        assert messages['file_id_mesgs'][0]["serial_number"] == serial_number
        assert messages['file_id_mesgs'][1]["serial_number"] == serial_number

class TestComponentExpansion:
    def test_sub_field_and_component_expansion(self):
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read()

        assert len(errors) == 0

        rider_position_event_mesgs = [mesg for mesg in messages['event_mesgs'] if 'gear_change_data' in mesg]

        index = 0
        for mesg in rider_position_event_mesgs:
            expected = Data.gear_change_data[index]
            assert mesg['front_gear_num'] == expected['front_gear_num']
            assert mesg['front_gear'] == expected['front_gear']
            assert mesg['rear_gear_num'] == expected['rear_gear_num']
            assert mesg['rear_gear'] == expected['rear_gear']
            assert mesg['data'] == expected['data']
            assert mesg['gear_change_data'] == expected['gear_change_data']

            index += 1

    @pytest.mark.parametrize(
        "option_status",
        [
            (True),
            (False),
            (None)
        ], ids=["Set to True", "Set to False", "Default should expand components"]
    )
    def test_component_expansion_options(self, option_status):
        '''Tests the validity of expanding components of messages decoded from a fit file'''
        stream = Stream.from_file('tests/fits/WithGearChangeData.fit')
        decoder = Decoder(stream)
        if option_status is not None:
            messages, errors = decoder.read(expand_components=option_status, merge_heart_rates=False)
        else:
            messages, errors = decoder.read()

        assert len(errors) == 0

        for message in messages['record_mesgs']:
            if option_status is True or option_status is None:
                assert message['speed'] == message['enhanced_speed']
                assert message['altitude'] == message['enhanced_altitude']
            else:
                assert 'enhanced_speed' not in message
                assert 'enhanced_altitude' not in message

    def test_hr_message_component_expansion(self):
        '''Tests component expansion given heart rate messages.'''
        stream = Stream.from_file('tests/fits/HrmPluginTestActivity.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        assert messages['hr_mesgs'][0]['event_timestamp'] == 1242209

        hr_mesgs = messages['hr_mesgs']

        index = 0
        for message in hr_mesgs:
            if isinstance(message['event_timestamp'], float):
                assert message['event_timestamp'] == pytest.approx(Data.hrm_plugin_test_activity_expected[index])
                index += 1
                continue
            for timestamp in message['event_timestamp']:
                assert timestamp == pytest.approx(Data.hrm_plugin_test_activity_expected[index])
                index += 1

    def test_enum_component_expansion(self):
        '''Tests component expansion in a monitoring file which includes expanded components which are enums.'''
        stream = Stream.from_byte_array(Data.fit_file_monitoring)
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0
        assert len(messages['monitoring_mesgs']) == 4
        assert messages['monitoring_mesgs'][0]['activity_type'] == "running" and messages['monitoring_mesgs'][0]['intensity'] == 3
        assert messages['monitoring_mesgs'][0]['cycles'] == 10

        assert messages['monitoring_mesgs'][1]['activity_type'] == "walking" and messages['monitoring_mesgs'][1]['intensity'] == 0
        assert messages['monitoring_mesgs'][1]['cycles'] == 30

        assert messages['monitoring_mesgs'][2]['activity_type'] == 30 and messages['monitoring_mesgs'][2]['intensity'] == 0
        assert messages['monitoring_mesgs'][2]['cycles'] == 15

        assert 'activity_type' not in messages['monitoring_mesgs'][3] and 'intensity' not in messages['monitoring_mesgs'][3]
        assert messages['monitoring_mesgs'][3]['cycles'] == 15

class TestMergeHeartrates:
    '''Set of tests which verify the functionality of merging heartrates to records when decoding.'''
    @pytest.mark.parametrize(
            "option_status, expected",
            [
                (True, False),
                (False, True),
                (None, False)
            ], ids=["Set to True", "Set to False", "Default should merge heart rates"]
        )
    def test_merge_heart_rates_options(self, option_status, expected):
        '''Tests that all the options settings for merge_heart_rates work as expected when decoding.'''
        stream = Stream.from_file('tests/fits/HrmPluginTestActivity.fit')
        decoder = Decoder(stream)

        if option_status is not None:
            messages, errors = decoder.read(merge_heart_rates=option_status)
        else:
            messages, errors = decoder.read()

        assert len(errors) == 0

        missing_hr = False
        for message in messages['record_mesgs']:
            if 'heart_rate' not in message:
                missing_hr = True
        assert missing_hr == expected

    def test_merge_heart_rate_fails_without_scale_and_offset(self):
        '''Tests to ensure that decoding fails when merge_heart_rates == True but apply_scale_and_offset == False'''
        stream = Stream.from_file('tests/fits/HrmPluginTestActivity.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read(apply_scale_and_offset=False)
        assert len(errors) == 1

    def test_merge_heart_rate_fails_without_expand_components(self):
        '''Tests to ensure that decoding fails when merge_heart_rates == True but expand_components == False'''
        stream = Stream.from_file('tests/fits/HrmPluginTestActivity.fit')
        decoder = Decoder(stream)
        messages, errors = decoder.read(expand_components=False)
        assert len(errors) == 1

class TestAccumulatedFields:
    def test_expanded_components_expand_with_fields_that_accumulate(self):
        '''Tests that expanding components which are set to accumulate, accumulate properly.'''
        stream = Stream.from_byte_array(Data.fit_file_accumulated_components)
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        assert messages['record_mesgs'][0]['cycles'] == 254
        assert messages['record_mesgs'][0]['total_cycles'] == 254

        assert messages['record_mesgs'][1]['cycles'] == 0
        assert messages['record_mesgs'][1]['total_cycles'] == 256

        assert messages['record_mesgs'][2]['cycles'] == 1
        assert messages['record_mesgs'][2]['total_cycles'] == 257

    def test_expanded_components_which_accumulate_and_have_initial_value_scale_and_accumulate(self):
        '''Tests that when an accumulated, expanded component field that is given an initial value is scaled accordingly in accumulation.'''
        stream = Stream.from_byte_array(Data.fit_file_compressed_speed_distance_with_initial_distance)
        decoder = Decoder(stream)
        messages, errors = decoder.read()
        assert len(errors) == 0

        # The first distance field is not expanded from a compressedSpeedDistance field
        assert messages['record_mesgs'][0]['distance'] == 2
        assert messages['record_mesgs'][1]['distance'] == 264
        assert messages['record_mesgs'][2]['distance'] == 276

    @pytest.mark.parametrize(
        "mesg",
        [
            pytest.param({'cycles': 9, 'total_cycles': 19}, id="component field decoded before accumulated field"),
            pytest.param({'total_cycles': 19, 'cycles': 9}, id="accumulated field decoded before component field"),
        ],
    )
    def test_decoding_accumulated_field_alongside_its_component_field_does_not_throw(self, mesg):
        '''Tests that decoding an accumulated field alongside its component field keeps the explicit value.'''
        messages, errors = _encode_then_decode([{
            'mesg_num': Profile['mesg_num']['RECORD'],
            'mesg': mesg,
        }])

        assert len(errors) == 0
        assert len(messages['record_mesgs']) == 1
        assert messages['record_mesgs'][0]['cycles'] == 9
        assert messages['record_mesgs'][0]['total_cycles'] == 19

class TestDecoderExceptions:
    '''Set of tests which verifies behavior of the decoder when various exceptions are raised'''
    @pytest.mark.parametrize(
        "exception",
        [
            KeyboardInterrupt,
            SystemExit,
        ], ids=["KeyboardInterrupt", "SystemExit"]
    )
    def test_keyboard_interrupt_and_system_exit_exceptions_are_rethrown(self, mocker, exception):
        '''Tests to ensure that the decoder rethrows KeyboardInterrupt and SystemExit exceptions'''
        stream = Stream.from_byte_array(Data.fit_file_short)
        decoder = Decoder(stream)

        mocked_is_fit = mocker.patch('garmin_fit_sdk.Decoder.is_fit')
        mocked_is_fit.side_effect = exception

        with pytest.raises(exception):
            decoder.read()

    @pytest.mark.parametrize(
        "exception",
        [
            Exception,
            RuntimeError,
            BufferError,
            LookupError,
            IndexError
        ], ids=["Generic Exception", "RuntimeError", "BufferError", "LookupError", "IndexError"]
    )
    def test_other_exceptions_are_not_rethrown(self, mocker, exception):
        '''Tests to ensure that the decoder does not rethrow other exceptions'''
        stream = Stream.from_byte_array(Data.fit_file_short)
        decoder = Decoder(stream)

        mocked_is_fit = mocker.patch('garmin_fit_sdk.Decoder.is_fit')
        mocked_is_fit.side_effect = exception

        messages, errors = decoder.read()

        assert len(errors) == 1

def test_mesg_listener():
    '''Tests that a message listener passed to the decoder is correctly called.'''
    stream = Stream.from_byte_array(Data.fit_file_short)
    decoder = Decoder(stream)

    def mesg_listener(mesg_num, message):
        raise Exception("The message listener was called!")

    messages, errors = decoder.read(mesg_listener=mesg_listener)

    assert len(errors) == 1
    assert str(errors[0]) == "The message listener was called!"


def _build_fit(mesg_num, field_defs, records):
    '''Build a minimal valid FIT file from a message definition and data records.

    Args:
        mesg_num: Global message number.
        field_defs: List of (field_num, size_bytes, base_type_num) tuples.
        records: List of bytes/bytearray, each being the concatenated raw field data.
    '''
    defn = bytearray([0x40, 0x00, 0x00])  # definition header, reserved, little-endian
    defn += struct.pack('<H', mesg_num)
    defn.append(len(field_defs))
    for field_num, size_bytes, base_type in field_defs:
        defn += bytes([field_num, size_bytes, base_type | FIT.BASE_TYPE_DEFINITIONS[base_type]['endian_flag']])

    data = bytearray()
    for rec in records:
        data += b'\x00' + bytearray(rec)

    data_section = defn + data

    header = bytearray([0x0E, 0x20])
    header += struct.pack('<H', 1000)
    header += struct.pack('<I', len(data_section))
    header += b'.FIT'
    header += struct.pack('<H', CrcCalculator.calculate_crc(header, 0, 12))

    full = header + data_section
    full += struct.pack('<H', CrcCalculator.calculate_crc(full, 0, len(full)))
    return full


_RECORD = Profile['mesg_num']['RECORD']
_MONITORING = Profile['mesg_num']['MONITORING']
_UINT8 = FIT.BASE_TYPE['UINT8']
_UINT16 = FIT.BASE_TYPE['UINT16']
_UINT32 = FIT.BASE_TYPE['UINT32']
_UINT64 = FIT.BASE_TYPE['UINT64']
_BYTE = FIT.BASE_TYPE['BYTE']


class TestComponentExpansionByBaseType:
    '''Parametrized tests for component expansion across source and target base types.

    Uses real FIT profile messages to verify
    that the decoder correctly expands component fields and applies scale/offset.
    '''

    @pytest.mark.parametrize(
        'mesg_num,field_defs,record_data,mesg_key,expected',
        [
            pytest.param(
                _RECORD, [(6, 2, _UINT16)], struct.pack('<H', 1390),
                'record_mesgs', {'speed': 1.39, 'enhanced_speed': 1.39},
                id='UINT16 speed -> UINT32 enhanced_speed, scale only',
            ),
            pytest.param(
                _RECORD, [(6, 2, _UINT16)], struct.pack('<H', 5000),
                'record_mesgs', {'speed': 5.0, 'enhanced_speed': 5},
                id='UINT16 speed -> UINT32 enhanced_speed, integer result',
            ),
            pytest.param(
                _RECORD, [(2, 2, _UINT16)], struct.pack('<H', 3000),
                'record_mesgs', {'altitude': 100.0, 'enhanced_altitude': 100},
                id='UINT16 altitude -> UINT32 enhanced_altitude, positive',
            ),
            pytest.param(
                _RECORD, [(2, 2, _UINT16)], struct.pack('<H', 2500),
                'record_mesgs', {'altitude': 0.0, 'enhanced_altitude': 0},
                id='UINT16 altitude -> UINT32 enhanced_altitude, zero',
            ),
            pytest.param(
                _RECORD, [(2, 2, _UINT16)], struct.pack('<H', 2000),
                'record_mesgs', {'altitude': -100.0, 'enhanced_altitude': -100},
                id='UINT16 altitude -> UINT32 enhanced_altitude, negative',
            ),
            pytest.param(
                _RECORD, [(18, 1, _UINT8)], bytes([100]),
                'record_mesgs', {'cycles': 100, 'total_cycles': 100},
                id='UINT8 cycles -> UINT32 total_cycles, accumulated',
            ),
            pytest.param(
                _RECORD, [(18, 1, _UINT8)], bytes([254]),
                'record_mesgs', {'cycles': 254, 'total_cycles': 254},
                id='UINT8 cycles -> UINT32 total_cycles, max non-invalid',
            ),
            pytest.param(
                _RECORD, [(8, 3, _BYTE)], bytes([0x8B, 0x00, 0x08]),
                'record_mesgs', {'speed': 1.39, 'distance': 8, 'enhanced_speed': 1.39},
                id='BYTE[3] compressed_speed_distance -> multi-component cascade',
            ),
            pytest.param(
                _MONITORING,
                [(24, 1, _BYTE), (3, 4, _UINT32)],
                bytes([0x61]) + struct.pack('<I', 20),
                'monitoring_mesgs',
                {'activity_type': 'running', 'intensity': 3, 'cycles': 10.0},
                id='BYTE -> enum activity_type + UINT8 intensity, multi-component',
            ),
            pytest.param(
                _MONITORING,
                [(24, 1, _BYTE), (3, 4, _UINT32)],
                bytes([0x06]) + struct.pack('<I', 30),
                'monitoring_mesgs',
                {'activity_type': 'walking', 'intensity': 0, 'cycles': 15.0},
                id='BYTE -> enum activity_type=walking, intensity=0',
            ),
        ],
    )
    def test_component_expansion(self, mesg_num, field_defs, record_data, mesg_key, expected):
        data = _build_fit(mesg_num, field_defs, [record_data])
        stream = Stream.from_byte_array(data)
        decoder = Decoder(stream)
        messages, errors = decoder.read(merge_heart_rates=False)
        assert len(errors) == 0
        msg = messages[mesg_key][0]
        for key, val in expected.items():
            if isinstance(val, float):
                assert msg[key] == pytest.approx(val)
            else:
                assert msg[key] == val


# MARK: Invalid Value Tests

class TestInvalidValues:
    '''Set of tests which verifies the decoder correctly drops invalid field values from messages.'''
    @pytest.mark.parametrize(
        "label, recordMesg",
        [
            pytest.param("Enum",   {'activity_type': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['ENUM']]['invalid']},    id="Enum"),
            pytest.param("SInt8",  {'left_pco': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['SINT8']]['invalid']},        id="SInt8"),
            pytest.param("UInt8",  {'cadence': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['UINT8']]['invalid']},          id="UInt8"),
            pytest.param("SInt16", {'grade': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['SINT16']]['invalid'] / 100},     id="SInt16"),
            pytest.param("UInt16", {'power': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['UINT16']]['invalid']},           id="UInt16"),
            pytest.param("SInt32", {'position_lat': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['SINT32']]['invalid']},    id="SInt32"),
            pytest.param("UInt32", {'timestamp': FIT.BASE_TYPE_DEFINITIONS[FIT.BASE_TYPE['UINT32']]['invalid']},       id="UInt32"),
        ],
    )
    def test_fields_that_have_invalid_values_are_dropped(self, label, recordMesg):
        messages, errors = _encode_then_decode([{
            'mesg_num': Profile['mesg_num']['RECORD'],
            'mesg': {**recordMesg, 'heart_rate': 60},
        }])

        assert len(errors) == 0

        # The invalid fields should not be present
        assert messages['record_mesgs'] == [{ 'heart_rate': 60}]

    def test_fields_with_components_that_have_invalid_values_are_dropped(self):
        messages, errors = _encode_then_decode([{
            'mesg_num': Profile['mesg_num']['RECORD'],
            'mesg': {'speed': 65.535, 'heart_rate': 60},
        }])

        assert len(errors) == 0

        # The invalid speed field and its component should not be present
        assert messages['record_mesgs'] == [{'heart_rate': 60}]

class TestInvalidFloatValues:
    '''Tests that float32/float64 invalid byte patterns (NaN when unpacked) are treated as absent fields.'''

    def _decode_float_field(self, base_type_key, field_bytes):
        mesg_num = DEFAULT_CUSTOM_MESG_NUM
        _add_custom_mesg_to_profile(mesg_num, 'float_mesg', {
            0: {'name': 'float_field', 'type': base_type_key, 'base_type': base_type_key},
        })
        try:
            data = _build_fit(mesg_num, [(0, len(field_bytes), FIT.BASE_TYPE[base_type_key.upper()])], [field_bytes])
            stream = Stream.from_byte_array(data)
            decoder = Decoder(stream)
            messages, errors = decoder.read(convert_types_to_strings=False, convert_datetimes_to_dates=False)
            return messages, errors
        finally:
            Profile['messages'].pop(mesg_num, None)

    @pytest.mark.parametrize('base_type,field_bytes', [
        pytest.param('float32', b'\xff\xff\xff\xff',       id='Float32 single NaN'),
        pytest.param('float64', b'\xff' * 8,               id='Float64 single NaN'),
        pytest.param('float32', b'\xff\xff\xff\xff' * 2,   id='Float32 array all NaN'),
        pytest.param('float64', b'\xff' * 16,              id='Float64 array all NaN'),
        pytest.param('float32', struct.pack('<f', float('nan')), id='Float32 quiet NaN'),
        pytest.param('float64', struct.pack('<d', float('nan')), id='Float64 quiet NaN'),
    ])
    def test_nan_bytes_dropped(self, base_type, field_bytes):
        '''NaN byte patterns should result in the field being absent from the decoded message.'''
        messages, errors = self._decode_float_field(base_type, field_bytes)
        assert errors == []
        assert 'float_field' not in messages['float_mesg_mesgs'][0]

    @pytest.mark.parametrize('base_type,field_bytes,expected', [
        pytest.param('float32', struct.pack('<f', 1.5), 1.5, id='Float32 valid'),
        pytest.param('float64', struct.pack('<d', 1.5), 1.5, id='Float64 valid'),
        pytest.param('float32', struct.pack('<f', float('inf')), float('inf'), id='Float32 infinity'),
        pytest.param('float64', struct.pack('<d', float('-inf')), float('-inf'), id='Float64 negative infinity'),
    ])
    def test_valid_float_field_is_present(self, base_type, field_bytes, expected):
        '''A valid float value should decode successfully and be present in the message.'''
        messages, errors = self._decode_float_field(base_type, field_bytes)
        assert errors == []
        assert messages['float_mesg_mesgs'][0].get('float_field') == pytest.approx(expected)

    @pytest.mark.parametrize('base_type,type_code,size', [
        pytest.param('float32', 'f', 4, id='Float32 mixed array'),
        pytest.param('float64', 'd', 8, id='Float64 mixed array'),
    ])
    def test_mixed_float_array_preserves_invalid_positions(self, base_type, type_code, size):
        field_bytes = b'\xff' * size + struct.pack('<' + type_code, 1.5) + b'\xff' * size
        messages, errors = self._decode_float_field(base_type, field_bytes)
        assert errors == []
        assert messages['float_mesg_mesgs'][0]['float_field'] == [None, 1.5, None]
